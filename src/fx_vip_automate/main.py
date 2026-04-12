import logging
import os
import time

import MetaTrader5 as mt5
import keyring as kr

from fx_vip_automate.fxconnection import FXHTMLParser, FXStreetClient, ForumService, MessageParser, Order
from fx_vip_automate.log_setup import setup_logging
from fx_vip_automate.mt_client import MT5Trader
from fx_vip_automate.symbols import TRADE_SYMBOLS

logger = logging.getLogger(__name__)
RELEVANT_SYMBOLS = [
    "EURUSD",
    "GBPUSD",
    "USDJPY",
    "AUDUSD",
    "USDCAD",
    "EURGBP",
    "EURJPY",
    "XAUUSD",
]


def get_forum_client(email, password):
    logger.debug("Creating forum client for user %s", email)
    fx_client = FXStreetClient(email, password)
    return ForumService(fx_client)


def get_last_forum_page(forum_client):
    first_page = forum_client.get_welcome_page()
    last_page_url = forum_client.get_last_page_url(first_page.text)
    logger.info("Fetching latest forum page from %s", last_page_url)
    last_page = forum_client.client.get_page(last_page_url)
    return last_page


def get_penultimate_page(forum_client):
    penultimate_page_url = forum_client.get_penultimate_page_url()
    logger.info("Fetching penultimate forum page from %s", penultimate_page_url)
    penultimate_page = forum_client.client.get_page(penultimate_page_url)
    return penultimate_page


def parse_page(parser, date=None):
    logger.debug("Parsing forum page for date %s", date or "today")
    parser.get_posts()
    parser.get_table()
    parser.get_parts()
    parser.filter_date(parser.parts, date)


def get_valid_messages(parser):
    valid_messages = parser.filter_order_messages(parser.current_messages)
    logger.info("Collected %s valid trading messages", len(valid_messages))
    return valid_messages


def have_all_symbols(messages, required_symbols):
    def get_symbol(message):
        span = message.find("span", class_="theme")
        span_parts = span.text.split()
        return span_parts[-1].replace("/", "")

    symbols = []
    for msg in messages:
        symbol = get_symbol(msg)
        symbols.append(symbol)

    all_in = set(required_symbols).issubset(set(symbols))
    if all_in:
        logger.info("All required symbols are present in the loaded messages")
    else:
        missing_symbols = sorted(set(required_symbols) - set(symbols))
        logger.warning("Missing symbols from latest page: %s", missing_symbols)
    return all_in


def process_messages(messages):
    message_parser = MessageParser()
    symbol_classes = []
    logger.info("Processing %s messages into trading orders", len(messages))
    for message in messages:
        index = len(symbol_classes)
        symbol = message_parser.get_symbol(message)

        symbol_class = TRADE_SYMBOLS.get(symbol, None)
        if symbol_class is None:
            logger.warning("Skipping message with unsupported symbol %s", symbol)
            continue

        symbol_classes.append(symbol_class)
        zones = message_parser.get_zones(message)
        logger.debug("Found %s zones for symbol %s", len(zones), symbol)

        for zone in zones:
            price_levels, is_zone, order_type = message_parser.parse_order(zone.text)

            order = Order(symbol, order_type, price_levels, is_zone)
            symbol_classes[index].add_order(order)
            logger.debug(
                "Prepared %s order for %s with prices=%s is_zone=%s",
                order_type,
                symbol,
                price_levels,
                is_zone,
            )

    logger.info("Prepared %s symbol trade containers", len(symbol_classes))
    return symbol_classes


def load_valid_messages_for_current_date(forum_client):
    logger.info("Loading forum messages for the current trading date")
    last_page = get_last_forum_page(forum_client)

    last_page_parser = FXHTMLParser(last_page.text)
    parse_page(last_page_parser)

    valid_messages = get_valid_messages(last_page_parser)

    if not have_all_symbols(valid_messages, RELEVANT_SYMBOLS):
        penultimate_page = get_penultimate_page(forum_client)
        penultimate_page_parser = FXHTMLParser(penultimate_page.text)
        parse_page(penultimate_page_parser)
        valid_messages += get_valid_messages(penultimate_page_parser)
        logger.info("Appended messages from the penultimate page; total messages=%s", len(valid_messages))

    return valid_messages


def wait_for_relevant_symbols(forum_client, retry_interval_seconds):
    attempt = 1
    while True:
        logger.info("Checking availability of required symbols for current date, attempt %s", attempt)
        valid_messages = load_valid_messages_for_current_date(forum_client)
        if have_all_symbols(valid_messages, RELEVANT_SYMBOLS):
            logger.info("Required symbols for the current date are available")
            return valid_messages

        logger.warning(
            "Required symbols are not available yet. Pausing for %s seconds before retrying",
            retry_interval_seconds,
        )
        time.sleep(retry_interval_seconds)
        attempt += 1


def get_orders_from_fx_forum(retry_interval_seconds):
    space = "FX_VIP"
    email = "munzarmarek@protonmail.com"
    password = kr.get_password(space, email)

    forum_client = get_forum_client(email, password)
    valid_messages = wait_for_relevant_symbols(forum_client, retry_interval_seconds)
    logger.info("Messages loaded from FX forum")
    orders = process_messages(valid_messages)
    logger.info("Orders prepared from FX forum messages")
    return orders


def config_mt5_client():
    server = "PurpleTrading-Demo"
    path = r"C:\Program Files\Purple Trading MT5 Terminal\terminal64.exe"

    space = "MT5"
    login = 20056001
    password = kr.get_password(space, str(login))

    mt5_client = MT5Trader(login, password, server, path)
    logger.info("Connecting to MetaTrader 5 server %s", server)
    if not mt5_client.connect():
        raise RuntimeError("Unable to connect to MetaTrader 5")

    return mt5_client


def set_up_trades(mt5_client, order):
    action = mt5.TRADE_ACTION_PENDING
    lot = 0.01
    magic = 10009
    comment = "VIP zone"
    symbol_info = mt5_client.symbol_info(order.symbol)
    if symbol_info is None:
        logger.warning("Skipping %s because symbol info is unavailable", order.symbol)
        return

    for resistance in order.resistance:
        border = min(resistance.price)
        if symbol_info.ask > border:
            logger.info(
                "Skipping sell limit for %s because ask=%s is above border=%s",
                order.symbol,
                symbol_info.ask,
                border,
            )
            continue
        order_type = mt5.ORDER_TYPE_SELL_LIMIT

        if resistance.is_zone:
            s_l = order.stop_loss_zone / (10 ** (symbol_info.digits - 1))
        else:
            s_l = order.stop_loss / (10 ** (symbol_info.digits - 1))

        sl = border + s_l
        tp = border - s_l
        logger.debug(
            "Submitting sell limit for %s at price=%s sl=%s tp=%s",
            order.symbol,
            border,
            sl,
            tp,
        )

        mt5_client.place_order(
            action,
            order.symbol,
            lot,
            order_type,
            price=border,
            sl=sl,
            tp=tp,
            magic=magic,
            comment=comment,
        )

    for support in order.support:
        border = max(support.price)
        if symbol_info.bid < border:
            logger.info(
                "Skipping buy limit for %s because bid=%s is below border=%s",
                order.symbol,
                symbol_info.bid,
                border,
            )
            continue
        order_type = mt5.ORDER_TYPE_BUY_LIMIT

        if support.is_zone:
            s_l = order.stop_loss_zone / (10 ** (symbol_info.digits - 1))
        else:
            s_l = order.stop_loss / (10 ** (symbol_info.digits - 1))

        sl = border - s_l
        tp = border + s_l
        logger.debug(
            "Submitting buy limit for %s at price=%s sl=%s tp=%s",
            order.symbol,
            border,
            sl,
            tp,
        )

        mt5_client.place_order(
            action,
            order.symbol,
            lot,
            order_type,
            price=border,
            sl=sl,
            tp=tp,
            magic=magic,
            comment=comment,
        )


def main():
    log_level = os.getenv("FX_VIP_LOG_LEVEL", "INFO")
    retry_interval_seconds = int(os.getenv("FX_VIP_SYMBOL_RECHECK_SECONDS", "900"))
    run_id = setup_logging(log_level)
    mt5_client = None

    logger.info("Run started with log level %s", log_level.upper())
    logger.debug("Assigned run id %s", run_id)
    logger.info("Symbol availability recheck interval set to %s seconds", retry_interval_seconds)

    try:
        orders = get_orders_from_fx_forum(retry_interval_seconds)
        mt5_client = config_mt5_client()
        logger.info("Starting trade setup for %s symbol containers", len(orders))
        mt5_client.cancel_all_pending_orders()
        for order in orders:
            set_up_trades(mt5_client, order)
        logger.info("Run finished successfully")
    except Exception as e:
        logger.exception(f"Run failed with: {e}")
        raise
    finally:
        if mt5_client is not None and mt5_client.connected:
            mt5_client.disconnect()


if __name__ == "__main__":
    main()
