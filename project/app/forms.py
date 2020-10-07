from django import forms
from .models import Item

class ItemForm(forms.ModelForm):

    class Meta:
        model = Item
        fields = ('name', 'quantity', 'size', 'shape', 'color_map')
        widgets = {
                    'name': forms.TextInput(attrs={'placeholder':'記入例：山田　太郎'}),
                    'quantity': forms.NumberInput(attrs={'min':1, max:100000}),
                    'size': forms.NumberInput(attrs={'min':1, 'max':1000}),
                    'shape': forms.TextInput(),
                    'color_map': forms.Select()
        }