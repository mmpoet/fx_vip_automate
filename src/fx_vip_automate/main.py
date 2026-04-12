import keyring as kr

from fx_vip_automate.fxconnection import FXStreetClient, ForumService, FXHTMLParser, MessageParser, Order
from fx_vip_automate.symbols import TRADE_SYMBOLS
from fx_vip_automate.mt_client import MT5Trader

import MetaTrader5 as mt5
print('imports')

def get_forum_client(email, password):
    fx_client = FXStreetClient(email, password)
    return ForumService(fx_client)

def get_last_forum_page(forum_client):
    first_page = forum_client.get_welcome_page()
    last_page_url = forum_client.get_last_page_url(first_page.text)
    last_page = forum_client.client.get_page(last_page_url)
    return last_page

def get_penultimate_page(forum_client):
    penultimate_page_url = forum_client.get_penultimate_page_url()
    penultimate_page = forum_client.client.get_page(penultimate_page_url)
    return penultimate_page

def parse_page(parser, date=None):
    parser.get_posts()
    parser.get_table()
    parser.get_parts()
    parser.filter_date(parser.parts, date)

def get_valid_messages(parser):
    return parser.filter_order_messages(parser.current_messages)

def have_all_symbols(messages, required_symbols):
    def get_symbol(message):
        span = message.find("span", class_="theme")
        span_parts = span.text.split()
        symbol = span_parts[-1].replace('/', '')
        return symbol

    symbols = []
    for msg in messages:
        symbol = get_symbol(msg)
        symbols.append(symbol)

    all_in = set(required_symbols).issubset(set(symbols))
    return all_in

def process_messages(messages):
    message_parser = MessageParser()
    symbol_classes = []
    for message in messages:
        index = len(symbol_classes)
        symbol = message_parser.get_symbol(message)

        symbol_class = TRADE_SYMBOLS.get(symbol, None)
        if symbol_class is None:
            continue

        symbol_classes.append(symbol_class)
        zones = message_parser.get_zones(message)

        for zone in zones:
            price_levels, is_zone, order_type = message_parser.parse_order(zone.text)

            order = Order(symbol, order_type, price_levels, is_zone)
            symbol_classes[index].add_order(order)

    return symbol_classes

def get_orders_from_fx_forum():
    SPACE = "FX_VIP"
    EMAIL = "munzarmarek@protonmail.com"
    PASSWORD = kr.get_password(SPACE, EMAIL)

    valid_symbols = [
        'EURUSD', 'GBPUSD', 'USDJPY', 'AUDUSD', 'USDCAD', 'EURGBP', 'EURJPY', 'XAUUSD'
    ]

    forum_client = get_forum_client(EMAIL, PASSWORD)
    last_page = get_last_forum_page(forum_client)

    last_page_parser = FXHTMLParser(last_page.text)
    parse_page(last_page_parser)

    valid_messages = get_valid_messages(last_page_parser)

    if not have_all_symbols(valid_messages, valid_symbols):
        penultimate_page = get_penultimate_page(forum_client)
        penultimate_page_parser = FXHTMLParser(penultimate_page.text)
        parse_page(penultimate_page_parser)
        valid_messages += get_valid_messages(penultimate_page_parser)
    orders = process_messages(valid_messages)
    return orders

def config_mt5_client():
    server = 'PurpleTrading-Demo'
    path = r'C:\Program Files\Purple Trading MT5 Terminal\terminal64.exe'

    space = 'MT5'
    login = 20056001
    password = kr.get_password(space, str(login))

    mt5_client = MT5Trader(login, password, server, path)
    mt5_client.connect()

    return  mt5_client

def set_up_trades(mt5_client, order):
    # TODO ... class Trader
    action = mt5.TRADE_ACTION_PENDING
    lot = 0.01
    magic = 10009
    comment = 'VIP zone'
    symbol_info = mt5_client.symbol_info(order.symbol)
    for resistance in order.resistance:
        border = min(resistance.price)
        if symbol_info.ask > border:
            continue
        order_type = mt5.ORDER_TYPE_SELL_LIMIT

        if resistance.is_zone:
            s_l = order.stop_loss_zone / (10 ** (symbol_info.digits - 1))
        else:
            s_l = order.stop_loss / (10 ** (symbol_info.digits - 1))

        sl = border + s_l
        tp = border - s_l

        mt5_client.place_order(action, order.symbol, lot, order_type, price=border, sl=sl, tp=tp, magic=magic,
                               comment=comment)

    for support in order.support:
        border = max(support.price)
        if symbol_info.bid < border:
            continue
        order_type = mt5.ORDER_TYPE_BUY_LIMIT

        if support.is_zone:
            s_l = order.stop_loss_zone / (10 ** (symbol_info.digits - 1))
        else:
            s_l = order.stop_loss / (10 ** (symbol_info.digits - 1))

        sl = border - s_l
        tp = border + s_l

        mt5_client.place_order(action, order.symbol, lot, order_type, price=border, sl=sl, tp=tp, magic=magic,
                               comment=comment)


def main():

    # date = None
    orders = get_orders_from_fx_forum()
    # MT5
    ##
    mt5_client = config_mt5_client()
    for order in orders:
        set_up_trades(mt5_client, order)

    # mt5_clinet.symbol_info(symbol)
    # account.currency
    # account.balance


if __name__ == '__main__':
    main()

# TODO Add daily check of the price, not just the current one