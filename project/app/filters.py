from django_filters import filters
from django_filters import FilterSet
from .models import Item

class MyOrderingFilter(filters.OrderingFilter):
    descending_fmt = '%s (降順) '

class ItemFilter(FilterSet):

    name = filters.CharFilter(label='名前', lookup_expr='contains')

    order_by = MyOrderingFilter(
        fields=(
            ('name', 'name'),
        ),
        field_labels={
            'name': '名前',
        },
        label='並び順'
    )

    class Meta:

        model = Item
        fields = ('name',)