from datetime import datetime
from dataclasses import dataclass
import requests

from bs4 import BeautifulSoup
from keyring import get_password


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

    def _get_payload(self) -> dict[str, str | None]:
        payload = {
            "action": "login",
            "email": self.user,
            "password": self.password,
            "submit": "+"
        }
        return payload

    def _create_session(self) -> requests.Session:
        session = requests.Session()
        session.headers.update({ "User-Agent": "Mozilla/5.0" })

        resp = session.post(self.URL_LOGIN, data=self._get_payload())
        resp.raise_for_status()

        return session

    def get_page(self, url):
        return self.session.get(url)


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
            return 1
        last_page = self._extract_max_page_number(links)
        self.last_page = last_page
        return last_page

    def get_penultimate_page_url(self, page=None):
        if self.last_page is None:
            if page is None:
                raise ValueError('Page cannot be None is self.last_page is None')
            self.get_last_page_number(page)

        penultimate_page = self.last_page - 1 if self.last_page != 1 else 1

        return self.generate_page_url(penultimate_page)

    def _get_pagination_links(self, page: str) -> list:
        soup = BeautifulSoup(page, 'html.parser')
        page_control = soup.find('div', class_='page_control')
        if not page_control:
            raise ValueError("Page control div not found in the provided HTML.")
        return page_control.find_all('a', class_='next', href=True)

    def _extract_max_page_number(self, links: list) -> int:
        page_numbers = [
            int(link['href'].split('active_page=')[1])
            for link in links
            if 'active_page=' in link['href']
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
        self.soup = BeautifulSoup(html, 'html.parser')
        self.posts = None
        self.table = None
        self.parts = None
        self.current_messages = []

    def get_posts(self):
        self.posts = self.soup.find('div', class_='posts')
        return self.posts

    def get_table(self):
        self.table = self.posts.find("table", class_="post topicvip")
        return self.table

    def get_parts(self):
        self.parts = self.table.find_all("tr", class_=True)

    def filter_date(self, messages, date=None):
        if date:
            date_str = self.validate_date(date)
        else:
            date_str = datetime.now().strftime("%d.%m.%Y")

        self.current_messages += [
            message for message in messages
            if (span := message.find("span", class_="date"))
               and span.text.startswith(date_str)
        ]

    def validate_date(self, date):
        raise NotImplemented

    def filter_order_messages(self, messages):
        cleaned = []
        daily_overview = "Denní expertní výhled trhu:"
        for message in messages:
            valid_message = message.find("span", class_="theme")
            if valid_message and valid_message.text.startswith(daily_overview):
                cleaned.append(message)

        return cleaned

    def reset_page(self, page):
        del self.soup
        self.soup = BeautifulSoup(page, 'html.parser')
        self.current_messages = []


class MessageParser:
    SPLITER = "institucionální"
    ORDER_TYPES = {
        'rezistence': 'resistance',
        'nabídka': 'resistance',
        'support': 'support',
        'poptávka': 'support'
    }

    def __init__(self):
        # self.soup = BeautifulSoup(post, 'html.parser')
        self.symbol = None

    def get_symbol(self, message):
        span = message.find("span", class_="theme")
        span_parts = span.text.split()
        symbol = span_parts[-1].replace('/', '')
        return symbol

    def parse_order(self, order: str):
        # split the text of order messege
        split_order = order.split(self.SPLITER)

        # split te price(s)
        split_order[0] = split_order[0].replace(" ", "")
        prices = split_order[0].split("-")
        price_levels = [float(price) for price in prices]

        # decide if it is a zone or not
        if len(price_levels) == 2:
            is_zone = True
        elif len(price_levels) == 1:
            is_zone = False
        else:
            raise ValueError()

        type_check = split_order[1].split()[0]
        order_type = self.ORDER_TYPES.get(type_check, None)

        return price_levels, is_zone, order_type

    def get_zones(self, message):
        message_text = message.find("div", class_="body")
        return [li for li in message_text.find_all('li') if li.find('strong')]


@dataclass
class Order:
    symbol: str
    order_type: str
    price: list[float]
    is_zone: bool
