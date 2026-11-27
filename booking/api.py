from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from booking.models import Reservation

class MyReservationsAPI(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        rows = Reservation.objects.filter(
            user=request.user
        ).order_by("pk").values("id", "purpose", "confirmed")
        return Response(list(rows))