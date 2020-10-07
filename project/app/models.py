from django.db import models
from django.core import validators

# Create your models here.

#フォームの部分

class Item(models.Model):

    name = models.CharField(
        verbose_name='名前',
        max_length=200
    )

    quantity = models.IntegerField(
        verbose_name='点の数',
        validators=[validators.MinValueValidator(1),
                    validators.MaxValueValidator(100000)]
    )

    size = models.IntegerField(
        verbose_name='点の大きさ',
        validators=[validators.MinValueValidator(1),
                    validators.MaxValueValidator(1000)]
    )

    shape = models.TextField(
        verbose_name='点の形'
    )

    COLOR_LIST = (
        ('Blues', 'Blues'),
        ('Greens', 'Greens'),
        ('Oranges', 'Oranges'),
        ('cm.jet', 'cm.jet')
    )

    color_map = models.CharField(
        verbose_name='色',
        choices=COLOR_LIST,
        default='Blues',
        max_length=200
    )

    created_at = models.DateTimeField(
        verbose_name='登録日',
        auto_now_add=True
    )

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = 'アイテム'
        verbose_name_plural = 'アイテム'
