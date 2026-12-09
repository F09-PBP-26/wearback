from datetime import timedelta
import uuid

from django.contrib.auth import authenticate, login, logout, get_user_model
from django.db import IntegrityError, transaction
from django.db.models import F, Prefetch, Q
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from config.csrf import TrustedOriginRegexSessionAuthentication as SessionAuthentication
from rest_framework import viewsets, status
from rest_framework.authentication import TokenAuthentication
from rest_framework.authtoken.models import Token
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
    action,
)
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.views import APIView

from listings.models import Listing
from main.auction_utils import (
    annotate_auction_listings,
    calculate_auction_end_at,
)
from main.models import Bid, CartItem, SavedDropoff, TransactionHistory
from main.serializers import (
    UserProfileSerializer,
    RegisterSerializer,
    AuctionListingSerializer,
    BidSerializer,
    CartItemSerializer,
    SavedDropoffSerializer,
    TransactionHistorySerializer,
    CheckoutSerializer,
)

User = get_user_model()


# --- 1. ENDPOINT AUTENTIKASI & PROFIL (UZA) ---

@csrf_exempt
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def api_login(request):
    identifier = (request.data.get("email") or request.data.get("username") or "").strip()
    password = request.data.get("password", "")

    user = authenticate(request, username=identifier, password=password)
    if user is None and "@" in identifier:
        matched = User.objects.filter(email__iexact=identifier).first()
        if matched:
            user = authenticate(request, username=matched.username, password=password)

    if user is None:
        return Response(
            {"status": False, "message": "Email atau password salah."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    login(request, user)

    token, _ = Token.objects.get_or_create(user=user)

    return Response({
        "status": True,
        "message": "Login berhasil.",
        "token": token.key,
        "user": UserProfileSerializer(user).data,
        "csrf_token": get_token(request),
    })

@csrf_exempt
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def api_register(request):
    serializer = RegisterSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()
        return Response(
            {
                "status": True,
                "message": "Registrasi berhasil.",
                "user": UserProfileSerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )
    return Response(
        {"status": False, "errors": serializer.errors},
        status=status.HTTP_400_BAD_REQUEST,
    )


@csrf_exempt
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def api_logout(request):
    logout(request)
    return Response({"status": True, "message": "Logout berhasil."})


@csrf_exempt
@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def api_profile(request):
    if request.method == "GET":
        return Response({
            "status": True,
            "user": UserProfileSerializer(request.user).data,
            "csrf_token": get_token(request),
        })

    serializer = UserProfileSerializer(request.user, data=request.data, partial=True)
    if serializer.is_valid():
        try:
            with transaction.atomic():
                serializer.save()
        except IntegrityError:
            return Response(
                {"status": False, "errors": {"email": ["Email sudah terdaftar."]}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response({
            "status": True,
            "message": "Profil diperbarui.",
            "user": serializer.data,
            "csrf_token": get_token(request),
        })
    return Response({"status": False, "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


# --- 2. ENDPOINT AUCTION (UZA) ---

class AuctionViewSet(viewsets.ReadOnlyModelViewSet):
    """
    The first positive offer stays pending until the listing seller approves it.
    Approval starts a 24-hour auction; each later approved bid adds 30 minutes.
    - GET /api/auctions/                                  -> Daftar lelang
    - GET /api/auctions/<id>/                             -> Detail & riwayat tawaran
    - POST /api/auctions/<id>/bid/                        -> Ajukan tawaran
    - GET /api/auctions/my-bids/                          -> Riwayat tawaran pembeli
    - GET /api/auctions/seller-auctions/                  -> Listing dan tawaran masuk penjual
    - POST /api/auctions/<id>/offers/<bid_id>/decision/   -> Setujui/tolak tawaran pertama
    """
    queryset = Listing.objects.all()
    serializer_class = AuctionListingSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        bid_queryset = Bid.objects.filter(
            status__in=[Bid.Status.APPROVED, Bid.Status.PENDING],
        ).select_related("bidder").order_by("-amount", "approved_at", "pk")
        queryset = annotate_auction_listings(
            Listing.objects.filter(price__isnull=False).select_related("seller"),
        ).prefetch_related(Prefetch("bids", queryset=bid_queryset, to_attr="auction_related_bids"))

        if self.action == "seller_auctions":
            queryset = queryset.filter(seller=self.request.user)
        else:
            queryset = queryset.filter(Q(stock__gt=0) | Q(auction_bid_count__gt=0))

        category = self.request.query_params.get("category", "").strip()
        if category:
            queryset = queryset.filter(category__iexact=category)

        search = self.request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(Q(name__icontains=search) | Q(description__icontains=search))

        ordering = self.request.query_params.get("ordering", "ending_soon")
        if ordering == "ending_soon":
            return queryset.order_by("-created_at", "-pk")
        if ordering == "price_ascending":
            return queryset.order_by("price", "-created_at", "-pk")
        if ordering == "price_descending":
            return queryset.order_by("-price", "-created_at", "-pk")
        return queryset.order_by("-created_at", "-pk")

    def list(self, request, *args, **kwargs):
        if request.query_params.get("ordering", "ending_soon") != "ending_soon":
            return super().list(request, *args, **kwargs)

        queryset = self.filter_queryset(self.get_queryset())
        auctions = list(queryset)
        for auction in auctions:
            auction.auction_end_at = calculate_auction_end_at(
                auction.auction_first_bid_at,
                auction.auction_bid_count,
            )
        auctions.sort(
            key=lambda auction: (
                auction.auction_end_at is None,
                auction.auction_end_at.timestamp() if auction.auction_end_at else float("inf"),
                -auction.created_at.timestamp(),
                -auction.pk,
            ),
        )
        page = self.paginate_queryset(auctions)
        serializer = self.get_serializer(page if page is not None else auctions, many=True)
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response(serializer.data)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    def bid(self, request, pk=None):
        serializer = BidSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"status": False, "errors": serializer.errors}, status=status.HTTP_400_BAD_REQUEST)

        amount = serializer.validated_data["amount"]
        now = timezone.now()
        with transaction.atomic():
            listing = get_object_or_404(Listing.objects.select_for_update(), pk=pk)
            if not listing.is_available:
                return Response(
                    {"status": False, "message": "Barang ini tidak tersedia untuk ditawar."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if listing.seller_id == request.user.pk:
                return Response(
                    {"status": False, "message": "Penjual tidak dapat menawar barang miliknya sendiri."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            approved_bids = Bid.objects.filter(listing=listing, status=Bid.Status.APPROVED)
            first_bid = approved_bids.order_by("approved_at", "pk").first()
            if first_bid:
                auction_end_at = calculate_auction_end_at(first_bid.approved_at, approved_bids.count())
                if auction_end_at <= now:
                    return Response(
                        {"status": False, "message": "Lelang untuk barang ini sudah berakhir."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            if first_bid is None:
                if Bid.objects.filter(listing=listing, status=Bid.Status.PENDING).exists():
                    return Response(
                        {"status": False, "message": "Tawaran pertama sedang menunggu persetujuan penjual."},
                        status=status.HTTP_409_CONFLICT,
                    )
                try:
                    with transaction.atomic():
                        bid = serializer.save(listing=listing, bidder=request.user, status=Bid.Status.PENDING)
                except IntegrityError:
                    return Response(
                        {"status": False, "message": "Tawaran pertama sedang menunggu persetujuan penjual."},
                        status=status.HTTP_409_CONFLICT,
                    )
                message = "Tawaran pertama dikirim dan menunggu persetujuan penjual."
            else:
                highest = approved_bids.order_by("-amount", "approved_at", "pk").first()
                if amount <= highest.amount:
                    return Response(
                        {
                            "status": False,
                            "message": "Tawaran harus lebih tinggi dari penawaran tertinggi saat ini.",
                            "current_price": str(highest.amount),
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                bid = serializer.save(
                    listing=listing,
                    bidder=request.user,
                    status=Bid.Status.APPROVED,
                    approved_at=now,
                )
                message = "Tawaran berhasil diajukan."

        auction = self.get_queryset().get(pk=listing.pk)

        return Response(
            {
                "status": True,
                "message": message,
                "bid": BidSerializer(bid, context=self.get_serializer_context()).data,
                "auction": AuctionListingSerializer(auction, context=self.get_serializer_context()).data,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=["get"], permission_classes=[IsAuthenticated], url_path="my-bids")
    def my_bids(self, request):
        bids = Bid.objects.filter(bidder=request.user).select_related("listing", "listing__seller").order_by("-created_at")
        page = self.paginate_queryset(bids)
        results = BidSerializer(page if page is not None else bids, many=True, context=self.get_serializer_context()).data
        if page is not None:
            response = self.get_paginated_response(results)
            response.data["status"] = True
            return response
        return Response({"status": True, "results": results})

    @action(detail=False, methods=["get"], permission_classes=[IsAuthenticated], url_path="seller-auctions")
    def seller_auctions(self, request):
        queryset = self.filter_queryset(self.get_queryset()).order_by("-created_at", "-pk")
        page = self.paginate_queryset(queryset)
        results = AuctionListingSerializer(
            page if page is not None else queryset,
            many=True,
            context=self.get_serializer_context(),
        ).data
        if page is not None:
            response = self.get_paginated_response(results)
            response.data["status"] = True
            return response
        return Response({"status": True, "results": results})

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[IsAuthenticated],
        url_path=r"offers/(?P<bid_id>[^/.]+)/decision",
    )
    def decide_offer(self, request, pk=None, bid_id=None):
        decision = request.data.get("decision")
        if decision not in ("approve", "reject"):
            return Response(
                {"status": False, "message": "Pilihan harus berupa approve atau reject."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            listing = get_object_or_404(
                Listing.objects.select_for_update(),
                pk=pk,
                seller=request.user,
                price__isnull=False,
            )
            bid = get_object_or_404(
                Bid.objects.select_for_update(),
                pk=bid_id,
                listing=listing,
                status=Bid.Status.PENDING,
            )
            if not listing.is_available:
                return Response(
                    {"status": False, "message": "Barang ini tidak tersedia untuk lelang."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if Bid.objects.filter(listing=listing, status=Bid.Status.APPROVED).exists():
                return Response(
                    {"status": False, "message": "Lelang untuk barang ini sudah dimulai."},
                    status=status.HTTP_409_CONFLICT,
                )

            if decision == "approve":
                bid.status = Bid.Status.APPROVED
                bid.approved_at = timezone.now()
                bid.save(update_fields=["status", "approved_at"])
                message = "Tawaran disetujui. Lelang telah dimulai."
            else:
                bid.status = Bid.Status.REJECTED
                bid.save(update_fields=["status"])
                message = "Tawaran ditolak."

        auction = self.get_queryset().get(pk=listing.pk)
        return Response(
            {
                "status": True,
                "message": message,
                "bid": BidSerializer(bid, context=self.get_serializer_context()).data,
                "auction": AuctionListingSerializer(auction, context=self.get_serializer_context()).data,
            },
            status=status.HTTP_200_OK,
        )


# --- 3. ENDPOINT TRANSACTIONS & CARTS (FATHIR) ---

class SavedDropoffViewSet(viewsets.ModelViewSet):
    serializer_class = SavedDropoffSerializer
    authentication_classes = [SessionAuthentication, TokenAuthentication]
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return SavedDropoff.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


@api_view(["GET", "HEAD"])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def transaction_history_list(request):
    now = timezone.now()

    TransactionHistory.objects.filter(
        buyer=request.user,
        status="ongoing",
        payment_deadline__isnull=False,
        payment_deadline__lte=now,
    ).update(
        status="cancelled",
        status_message="Payment time expired",
        updated_at=now,
    )

    transactions = (
        TransactionHistory.objects.filter(buyer=request.user)
        .select_related("dropoff_location")
        .order_by("-created_at")
    )
    serializer = TransactionHistorySerializer(transactions, many=True, context={"request": request})

    return Response(serializer.data)


@api_view(["GET", "HEAD"])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def cart_list(request):
    cart_items = (
        CartItem.objects.filter(
            buyer=request.user,
            listing__isnull=False,
            listing__price__isnull=False,
        )
        .select_related("listing")
        .order_by("-created_at")
    )
    serializer = CartItemSerializer(cart_items, many=True)

    return Response(serializer.data)


@api_view(["POST"])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def cart_add(request, listing_id):
    listing = get_object_or_404(Listing, pk=listing_id)

    if listing.seller_id == request.user.pk:
        return Response(
            {"error": "You cannot add your own listing to your cart."},
            status=status.HTTP_403_FORBIDDEN,
        )

    if listing.bids.filter(status__in=["pending", "approved"]).exists():
        return Response(
            {"error": "This item is available through auction only."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if listing.price is None or listing.price <= 0:
        return Response(
            {"error": "This item does not have a valid price."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if listing.stock <= 0:
        return Response(
            {"error": "Item is out of stock."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        raw_quantity = request.data.get("quantity", 1)
        if isinstance(raw_quantity, bool):
            raise ValueError("Boolean is not a valid quantity")
        quantity = int(raw_quantity)
    except (TypeError, ValueError):
        return Response(
            {"error": "Invalid quantity."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if quantity < 1 or quantity > listing.stock:
        return Response(
            {"error": "Invalid quantity."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    cart_item, created = CartItem.objects.get_or_create(
        buyer=request.user,
        listing=listing,
        defaults={"quantity": quantity, "selected": True},
    )

    if not created:
        new_quantity = cart_item.quantity + quantity

        if new_quantity > listing.stock:
            return Response(
                {"error": "Quantity exceeds available stock."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        cart_item.quantity = new_quantity
        cart_item.save(update_fields=["quantity"])

    serializer = CartItemSerializer(cart_item)

    return Response(serializer.data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


@api_view(["PATCH"])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def cart_update(request, item_id):
    has_quantity = "quantity" in request.data
    has_selected = "selected" in request.data
    if not has_quantity and not has_selected:
        return Response(
            {"error": "Provide quantity or selected to update."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    with transaction.atomic():
        cart_item = get_object_or_404(
            CartItem.objects.select_related("listing").select_for_update(of=("self",)),
            id=item_id,
            buyer=request.user,
        )
        listing = cart_item.listing
        if listing is None or listing.price is None or listing.price <= 0:
            return Response(
                {"error": "This listing is no longer available."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        update_fields = []
        if has_quantity:
            raw_quantity = request.data.get("quantity")
            if isinstance(raw_quantity, bool):
                return Response(
                    {"error": "Invalid quantity."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            try:
                quantity = int(raw_quantity)
            except (TypeError, ValueError):
                return Response(
                    {"error": "Invalid quantity."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if listing.bids.filter(status__in=[Bid.Status.PENDING, Bid.Status.APPROVED]).exists():
                return Response(
                    {"error": "This item is available through auction only."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if listing.stock <= 0:
                return Response(
                    {"error": "Item is out of stock."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if quantity < 1:
                return Response(
                    {"error": "Invalid quantity."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if quantity > listing.stock:
                return Response(
                    {"error": "Quantity exceeds available stock."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            cart_item.quantity = quantity
            update_fields.append("quantity")

        if has_selected:
            selected = request.data.get("selected")
            if not isinstance(selected, bool):
                return Response(
                    {"error": "Invalid selected value."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            cart_item.selected = selected
            update_fields.append("selected")

        cart_item.save(update_fields=update_fields)

    serializer = CartItemSerializer(cart_item)
    return Response(serializer.data, status=status.HTTP_200_OK)


@api_view(["DELETE"])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def cart_delete(request, item_id):
    cart_item = get_object_or_404(CartItem, id=item_id, buyer=request.user)
    cart_item.delete()

    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["POST"])
@authentication_classes([TokenAuthentication, SessionAuthentication])
@permission_classes([IsAuthenticated])
def cart_checkout(request):
    input_serializer = CheckoutSerializer(data=request.data)
    input_serializer.is_valid(raise_exception=True)
    item_ids = list(set(input_serializer.validated_data["cart_item_ids"]))

    deadline = timezone.now() + timedelta(minutes=10)

    with transaction.atomic():
        cart_items = list(
            CartItem.objects
            .filter(buyer=request.user, id__in=item_ids, selected=True)
            .select_related("listing", "listing__seller")
            .select_for_update(of=("self",))
        )

        if not cart_items:
            return Response(
                {"error": "No selected cart items found."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        for item in cart_items:
            listing = item.listing

            if listing is None:
                return Response(
                    {"error": "A listing in your cart no longer exists."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if listing.seller_id == request.user.pk:
                return Response(
                    {"error": f"You cannot purchase your own listing ({listing.name})."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            if listing.bids.filter(status__in=[Bid.Status.PENDING, Bid.Status.APPROVED]).exists():
                return Response(
                    {"error": f"{listing.name} is in an auction and cannot be purchased through the cart."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if listing.price is None or listing.price <= 0:
                return Response(
                    {"error": f"{listing.name} has an invalid price."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if item.quantity < 1 or item.quantity > listing.stock:
                return Response(
                    {"error": f"Invalid quantity for {listing.name}."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        created = []
        for item in cart_items:
            listing = item.listing
            created.append(TransactionHistory.objects.create(
                buyer=request.user,
                listing=listing,
                order_number=f"WB-{uuid.uuid4().hex[:8].upper()}",
                item_name=listing.name,
                item_image_url=listing.image_url or "",
                price=listing.price * item.quantity,
                status="ongoing",
                item_count=item.quantity,
                seller_name=listing.seller.get_full_name().strip(),
                payment_deadline=deadline,
            ))

        CartItem.objects.filter(
            buyer=request.user, id__in=[item.id for item in cart_items]
        ).delete()

    serializer = TransactionHistorySerializer(created, many=True)
    return Response(serializer.data, status=status.HTTP_201_CREATED)