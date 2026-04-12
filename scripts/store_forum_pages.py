import keyring as kr
from pathlib import Path
from fxconnection import FXStreetClient, ForumService


FOLDER_PATH = r'C:\Users\munza\Documents\Projects\_data\fx_forum'


def main():
    folder_path = Path(FOLDER_PATH)

    SPACE = "FX_VIP"
    EMAIL = "munzarmarek@protonmail.com"
    PASSWORD = kr.get_password(SPACE, EMAIL)

    fx_client = FXStreetClient(EMAIL, PASSWORD)
    forum_client = ForumService(fx_client)

    last_page_number = forum_client.get_last_page_number(forum_client.get_welcome_page().text)

    for i in range(1, last_page_number + 1):
        page_url =  forum_client.generate_page_url(i)
        page = fx_client.get_page(page_url)

        Path(folder_path / f'{i}.html').write_bytes(page.content)


if __name__ == "__main__":
    main()