from django import template

register = template.Library()

@register.filter
def esta_disponible(mis_dispos, data):
    try:
        # data llega como "8,Lunes"
        bloque_id, dia = data.split(',')
        # Comparamos la tupla (int, string) en la lista que mandamos del views
        return (int(bloque_id), dia) in mis_dispos
    except:
        return False

@register.filter
def get_item(dictionary, key):
    """Permite acceder a dict[key] en template: {{ dict|get_item:key }}"""
    return dictionary.get(key)

@register.filter
def get_item_safe(dictionary, key):
    """Acceso seguro a dict con key como string"""
    if dictionary is None:
        return []
    return dictionary.get(str(key), [])