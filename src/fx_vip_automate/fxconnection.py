import logging
from dataclasses import dataclass
from datetime import datetime

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


def load_password(space: str, user: str) -> str | None:
    import keyring

    return keyring.get_password(space, user)


class FXStreetClient:
    URL_LOGIN = "https://www.fxstreet.cz/prihlasit-se.html"
    SPACE = "FX_VIP"

    def __init__(self, user_name: str, password: str | None = None):
        self.user = user_name
        self.password = password if password else load_password(self.SPACE, self.user)
        if not self.password:
            raise ValueError("Password not provided and not found in keyring")

        self.session = self._create_session()
        logger.info("FXStreet session created for user %s", self.user)

    def _get_payload(self) -> dict[str, str | None]:
        payload = {
            "action": "login",
            "email": self.user,
            "password": self.password,
            "submit": "+",
        }
        return payload

    def _create_session(self) -> requests.Session:
        session = requests.Session()
        session.headers.update({"User-Agent": "Mozilla/5.0"})

        logger.debug("Creating FXStreet session")
        resp = session.post(self.URL_LOGIN, data=self._get_payload())
        resp.raise_for_status()
        logger.debug("FXStreet login request completed with status %s", resp.status_code)

        return session

    def get_page(self, url):
        logger.debug("Fetching page %s", url)
        response = self.session.get(url)
        response.raise_for_status()
        logger.debug("Fetched page %s with status %s", url, response.status_code)
        return response


class ForumService:
    MAIN_URL = "https://www.fxstreet.cz/diskusni-forum+denni-expertni-vyhled-trhu.html"

    def __init__(self, client: FXStreetClient):
        self.client = client
        self.last_page = None

    def get_welcome_page(self):
        return self.client.get_page(self.MAIN_URL)

    def get_last_page_number(self, page: str) -> int:
        links = self._get_pagination_links(page)
        if not links:
            self.last_page = 1
            logger.info("Forum has a single page")
            return 1
        last_page = self._extract_max_page_number(links)
        self.last_page = last_page
        logger.info("Detected last forum page %s", last_page)
        return last_page

    def get_penultimate_page_url(self, page=None):
        if self.last_page is None:
            if page is None:
                raise ValueError("Page cannot be None is self.last_page is None")
            self.get_last_page_number(page)

        penultimate_page = self.last_page - 1 if self.last_page != 1 else 1
        logger.debug("Using penultimate forum page %s", penultimate_page)
        return self.generate_page_url(penultimate_page)

    def _get_pagination_links(self, page: str) -> list:
        soup = BeautifulSoup(page, "html.parser")
        page_control = soup.find("div", class_="page_control")
        if not page_control:
            raise ValueError("Page control div not found in the provided HTML.")
        return page_control.find_all("a", class_="next", href=True)

    def _extract_max_page_number(self, links: list) -> int:
        page_numbers = [
            int(link["href"].split("active_page=")[1])
            for link in links
            if "active_page=" in link["href"]
        ]
        if not page_numbers:
            raise ValueError("No valid 'active_page' parameters found in pagination links.")
        return max(page_numbers)

    def get_last_page_url(self, html: str) -> str:
        last_page = self.get_last_page_number(html)
        return self.generate_page_url(last_page)

    def generate_page_url(self, page_number):
        return f"{self.MAIN_URL}?active_page={page_number}"


class FXHTMLParser:
    def __init__(self, html):
        self.soup = BeautifulSoup(html, "html.parser")
        self.posts = None
        self.table = None
        self.parts = None
        self.current_messages = []

    def get_posts(self):
        self.posts = self.soup.find("div", class_="posts")
        logger.debug("Posts section parsed: found=%s", self.posts is not None)
        return self.posts

    def get_table(self):
        self.table = self.posts.find("table", class_="post topicvip")
        logger.debug("Topic table parsed: found=%s", self.table is not None)
        return self.table

    def get_parts(self):
        self.parts = self.table.find_all("tr", class_=True)
        logger.debug("Collected %s table rows", len(self.parts))

    def filter_date(self, messages, date=None):
        if date:
            date_str = self.validate_date(date)
        else:
            date_str = datetime.now().strftime("%d.%m.%Y")

        self.current_messages += [
            message
            for message in messages
            if (span := message.find("span", class_="date")) and span.text.startswith(date_str)
        ]
        logger.info("Filtered %s messages for date %s", len(self.current_messages), date_str)

    def validate_date(self, date_value):
        if isinstance(date_value, datetime):
            dt = date_value
        else:
            dt = datetime.strptime(date_value, "%d.%m.%Y")
        return dt.strftime("%d.%m.%Y")

    def filter_order_messages(self, messages):
        cleaned = []
        daily_overview = "Denní expertní výhled trhu:"
        for message in messages:
            valid_message = message.find("span", class_="theme")
            if valid_message and valid_message.text.startswith(daily_overview):
                cleaned.append(message)

        logger.info("Filtered %s order messages from %s dated messages", len(cleaned), len(messages))
        return cleaned

    def reset_page(self, page):
        del self.soup
        self.soup = BeautifulSoup(page, "html.parser")
        self.current_messages = []


class MessageParser:
    SPLITER = "institucionální"
    ORDER_TYPES = {
        "rezistence": "resistance",
        "nabídka": "resistance",
        "support": "support",
        "poptávka": "support",
    }

    def __init__(self):
        self.symbol = None

    def get_symbol(self, message):
        span = message.find("span", class_="theme")
        span_parts = span.text.split()
        symbol = span_parts[-1].replace("/", "")
        logger.debug("Parsed symbol %s from message", symbol)
        return symbol

    def parse_order(self, order: str):
        split_order = order.split(self.SPLITER)

        split_order[0] = split_order[0].replace(" ", "")
        prices = split_order[0].split("-")
        price_levels = [float(price) for price in prices]

        if len(price_levels) == 2:
            is_zone = True
        elif len(price_levels) == 1:
            is_zone = False
        else:
            raise ValueError()

        type_check = split_order[1].split()[0]
        order_type = self.ORDER_TYPES.get(type_check, None)
        logger.debug(
            "Parsed order text into order_type=%s price_levels=%s is_zone=%s",
            order_type,
            price_levels,
            is_zone,
        )

        return price_levels, is_zone, order_type

    def get_zones(self, message):
        message_text = message.find("div", class_="body")
        return [li for li in message_text.find_all("li") if li.find("strong")]


@dataclass
class Order:
    symbol: str
    order_type: str
    price: list[float]
    is_zone: bool
