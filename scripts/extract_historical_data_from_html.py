from datetime import datetime, timedelta
import logging
import os
from pathlib import Path
import time

import MetaTrader5 as mt5
import keyring as kr

from fx_vip_automate.fxconnection import FXHTMLParser, FXStreetClient, ForumService, MessageParser, Order
from fx_vip_automate.log_setup import setup_logging
from fx_vip_automate.mt_client import MT5Trader
from fx_vip_automate.symbols import TRADE_SYMBOLS
from fx_vip_automate.main import process_messages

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


def increase_date(date_value):
    if isinstance(date_value, datetime):
        dt = date_value
    else:
        dt = datetime.strptime(date_value, "%d.%m.%Y")
    dt += timedelta(days=1)

    # skip weekend
    while dt.weekday() >= 5:  # 5 = Saturday, 6 = Sunday
        dt += timedelta(days=1)

    return dt.strftime("%d.%m.%Y")


def parse_page(parser, date=None):
    logger.debug("Parsing forum page for date %s", date or "today")
    parser.get_posts()
    parser.get_table()
    parser.get_parts()
    parser.filter_date(parser.parts, date)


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


def main():
    log_level = os.getenv("FX_VIP_LOG_LEVEL", "INFO")
    run_id = setup_logging(log_level)

    logger.info("Run started with log level %s", log_level.upper())
    logger.debug("Assigned run id %s", run_id)


    html_path = r'C:\Users\munza\Documents\Projects\_data\fx_forum'
    csv_path = r'C:\Users\munza\Documents\Projects\_data\fx_zones'

    folder_path = Path(html_path)

    valid_symbols = RELEVANT_SYMBOLS

    date = '4.1.2015'
    # page = 0
    pages = 845
    valid_messages = []

    for page in range(1, pages + 1):
        date = increase_date(date)

        html_bytes = Path(folder_path / f"{page}.html").read_bytes()
        html_parser = FXHTMLParser(html_bytes)

        parse_page(html_parser, date)

        valid_messages = html_parser.filter_order_messages(html_parser.current_messages)

        if not have_all_symbols(valid_messages, valid_symbols):
            if page >= pages:
                continue
            next_html_bytes = Path(folder_path / f"{page + 1}.html").read_bytes()
            next_html_parser = FXHTMLParser(next_html_bytes)
            parse_page(next_html_parser, date)
            valid_messages += next_html_parser.filter_order_messages(next_html_parser.current_messages)
        if valid_messages:
            break
    orders = process_messages(valid_messages)

if __name__ == '__main__':
    main()
