CART_SESSION_KEY = "cart"


def cart_item_count(request):
    cart = request.session.get(CART_SESSION_KEY, {})
    return sum(cart.values())
