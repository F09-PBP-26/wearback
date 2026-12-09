import math
import uuid
from decimal import Decimal
from django.utils import timezone
from django.contrib.auth import get_user_model
from rest_framework import serializers
from listings.models import Listing
from main.auction_utils import calculate_auction_end_at, format_rupiah
from main.models import Bid, CartItem, DropoffLocation, SavedDropoff, TransactionHistory

User = get_user_model()


# --- 1. SERIALIZER AUTENTIKASI, PROFIL, & AUCTION (UZA) ---

class UserProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "last_name", "full_name", "location"]
        read_only_fields = ["id", "username"]

    def get_full_name(self, obj):
        return obj.get_full_name() or obj.email or obj.username

    def validate_email(self, value):
        email = (value or "").strip().lower()
        if not email:
            return None
        queryset = User.objects.filter(email__iexact=email)
        if self.instance is not None:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError("Email sudah terdaftar.")
        return email


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)
    email = serializers.EmailField(required=True)

    class Meta:
        model = User
        fields = ["email", "password", "first_name", "last_name", "location"]

    def validate_email(self, value):
        email = value.strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError("Email sudah terdaftar.")
        return email

    def create(self, validated_data):
        email = validated_data["email"]
        base_username = email.split("@")[0][:20]
        username = f"{base_username}_{uuid.uuid4().hex[:6]}"
        return User.objects.create_user(
            username=username,
            email=email,
            password=validated_data["password"],
            first_name=validated_data.get("first_name", ""),
            last_name=validated_data.get("last_name", ""),
            location=validated_data.get("location", ""),
        )


class BidSerializer(serializers.ModelSerializer):
    bidder_name = serializers.SerializerMethodField()
    listing_image = serializers.CharField(source="listing.image_url", read_only=True)
    listing_name = serializers.CharField(source="listing.name", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))

    class Meta:
        model = Bid
        fields = [
            "id",
            "listing",
            "listing_name",
            "listing_image",
            "bidder_name",
            "amount",
            "amount_display",
            "status",
            "status_display",
            "created_at",
            "approved_at",
        ]
        read_only_fields = ["id", "listing", "status", "created_at", "approved_at"]

    def get_bidder_name(self, obj):
        return obj.bidder.get_full_name() or obj.bidder.email or obj.bidder.username


class AuctionListingSerializer(serializers.ModelSerializer):
    seller_id = serializers.IntegerField(read_only=True)
    starting_price = serializers.DecimalField(source="price", max_digits=12, decimal_places=2, read_only=True)
    starting_price_display = serializers.SerializerMethodField()
    current_price = serializers.SerializerMethodField()
    current_price_display = serializers.SerializerMethodField()
    has_pending_bid = serializers.SerializerMethodField()
    total_bids = serializers.SerializerMethodField()
    winner = serializers.SerializerMethodField()
    image_url = serializers.SerializerMethodField()
    seller_name = serializers.SerializerMethodField()
    auction_started = serializers.SerializerMethodField()
    auction_end_at = serializers.SerializerMethodField()
    auction_ended = serializers.SerializerMethodField()
    auction_status = serializers.SerializerMethodField()
    is_seller = serializers.SerializerMethodField()
    bids = serializers.SerializerMethodField()

    class Meta:
        model = Listing
        fields = [
            "id",
            "name",
            "description",
            "category",
            "size",
            "condition",
            "image_url",
            "seller_id",
            "seller_name",
            "starting_price",
            "starting_price_display",
            "current_price",
            "current_price_display",
            "has_pending_bid",
            "total_bids",
            "auction_started",
            "auction_end_at",
            "auction_ended",
            "auction_status",
            "is_seller",
            "winner",
            "bids",
        ]

    def get_current_price(self, obj):
        return str(getattr(obj, "auction_highest_bid", None) or obj.price)

    def get_starting_price_display(self, obj):
        return format_rupiah(obj.price)

    def get_current_price_display(self, obj):
        return format_rupiah(getattr(obj, "auction_highest_bid", None) or obj.price)

    def get_has_pending_bid(self, obj):
        if hasattr(obj, "auction_pending_bid_count"):
            return obj.auction_pending_bid_count > 0
        return obj.bids.filter(status=Bid.Status.PENDING).exists()

    def get_total_bids(self, obj):
        if hasattr(obj, "auction_bid_count"):
            return obj.auction_bid_count
        return obj.bids.filter(status=Bid.Status.APPROVED).count()

    def get_winner(self, obj):
        if not self.get_auction_ended(obj):
            return None
        approved_bids = [bid for bid in self._related_bids(obj) if bid.status == Bid.Status.APPROVED]
        if not approved_bids:
            return None
        bidder = approved_bids[0].bidder
        return bidder.get_full_name() or bidder.email or bidder.username

    def get_auction_started(self, obj):
        return getattr(obj, "auction_first_bid_at", None) is not None

    def get_auction_end_at(self, obj):
        if hasattr(obj, "auction_end_at"):
            return obj.auction_end_at
        return calculate_auction_end_at(
            getattr(obj, "auction_first_bid_at", None),
            self.get_total_bids(obj),
        )

    def get_auction_ended(self, obj):
        end_at = self.get_auction_end_at(obj)
        return end_at is not None and end_at <= timezone.now()

    def get_auction_status(self, obj):
        if self.get_auction_ended(obj):
            return "ended"
        if self.get_auction_started(obj):
            return "live"
        if self.get_has_pending_bid(obj):
            return "awaiting_approval"
        return "open"

    def get_is_seller(self, obj):
        request = self.context.get("request")
        return bool(request and request.user.is_authenticated and request.user.pk == obj.seller_id)

    def get_image_url(self, obj):
        return getattr(obj, "image_url", "") or ""

    def get_seller_name(self, obj):
        seller = getattr(obj, "seller", None)
        if not seller:
            return ""
        return seller.get_full_name() or seller.email or seller.username

    def get_bids(self, obj):
        is_seller = self.get_is_seller(obj)
        bids = self._related_bids(obj)
        if not is_seller:
            bids = [bid for bid in bids if bid.status == Bid.Status.APPROVED]
        return BidSerializer(bids, many=True, context=self.context).data

    def _related_bids(self, obj):
        if hasattr(obj, "auction_related_bids"):
            return obj.auction_related_bids
        return list(obj.bids.select_related("bidder").order_by("-amount", "approved_at", "pk"))


# --- 2. SERIALIZER TRANSACTIONS & CARTS (FATHIR) ---

class TransactionHistorySerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    dropoff_location = serializers.SerializerMethodField()

    class Meta:
        model = TransactionHistory
        fields = [
            "id", "order_number", "listing",
            "item_name", "item_image_url", "item_summary",
            "price", "item_count",
            "seller_name",
            "status", "status_display", "status_message",
            "dropoff_location",
            "payment_deadline", "created_at", "updated_at", "completed_at",
        ]
        read_only_fields = fields

    def get_dropoff_location(self, obj):
        try:
            return obj.dropoff_location.address
        except DropoffLocation.DoesNotExist:
            return None


class CartItemSerializer(serializers.ModelSerializer):
    listing_id = serializers.IntegerField(read_only=True)
    listing_name = serializers.CharField(
        source="listing.name",
        read_only=True
    )
    listing_price = serializers.DecimalField(
        source="listing.price",
        max_digits=12,
        decimal_places=2,
        read_only=True
    )
    listing_image = serializers.URLField(
        source="listing.image_url",
        read_only=True
    )
    listing_stock = serializers.IntegerField(
        source="listing.stock",
        read_only=True
    )
    size = serializers.CharField(
        source="listing.size",
        read_only=True
    )
    condition = serializers.CharField(
        source="listing.get_condition_display",
        read_only=True
    )

    class Meta:
        model = CartItem
        fields = [
            "id", "listing_id",
            "listing_name", "listing_price", "listing_image", "listing_stock",
            "size", "condition",
            "quantity", "selected", "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate_quantity(self, value):
        if value < 1:
            raise serializers.ValidationError(
                "Quantity minimal 1."
            )

        if self.instance and self.instance.listing:
            if value > self.instance.listing.stock:
                raise serializers.ValidationError(
                    "Quantity melebihi stok yang tersedia."
                )

        return value

class SavedDropoffSerializer(serializers.ModelSerializer):
    name = serializers.CharField(
        max_length=100,
        required=False,
        allow_blank=True,
        default="Alamat Drop-off",
    )
    address = serializers.CharField(allow_blank=False, trim_whitespace=True)
    latitude = serializers.FloatField(min_value=-90.0, max_value=90.0)
    longitude = serializers.FloatField(min_value=-180.0, max_value=180.0)

    class Meta:
        model = SavedDropoff
        fields = ["id", "name", "address", "latitude", "longitude", "updated_at"]
        read_only_fields = ["id", "updated_at"]

    def validate_name(self, value):
        cleaned = value.strip()
        return cleaned or "Alamat Drop-off"

    def validate_address(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Address is required.")
        return cleaned

    def validate_latitude(self, value):
        if not math.isfinite(value):
            raise serializers.ValidationError("Latitude must be a finite number.")
        return value

    def validate_longitude(self, value):
        if not math.isfinite(value):
            raise serializers.ValidationError("Longitude must be a finite number.")
        return value


class CheckoutSerializer(serializers.Serializer):
    cart_item_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=False,
    )