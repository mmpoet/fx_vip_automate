import MetaTrader5 as mt5


class MT5Trader:
    def __init__(self, login=None, password=None, server=None, path=None):
        """
        Initialize the MT5Trader instance.

        :param login: Account login number.
        :param password: Account password.
        :param server: Broker server name.
        :param path: Path to the MetaTrader 5 terminal executable.
        """
        self.login = login
        self.password = password
        self.server = server
        self.path = path
        self.connected = False

    def connect(self):
        """
        Initialize connection to MetaTrader 5 terminal.

        :return: True if connected successfully, False otherwise.
        """
        if not mt5.initialize(path=self.path, login=self.login, password=self.password, server=self.server):
            print(f"initialize() failed, error code = {mt5.last_error()}")
            return False
        else:
            self.connected = True
            return True

    def disconnect(self):
        """
        Shutdown connection to MetaTrader 5 terminal.
        """
        mt5.shutdown()
        self.connected = False

    def get_account_info(self):
        """
        Retrieve account information.

        :return: AccountInfo namedtuple or None if not connected.
        """
        if self.connected:
            return mt5.account_info()
        else:
            print("Not connected to MetaTrader 5 terminal.")
            return None

    def place_order(self, action, symbol, lot, order_type, price=None, sl=None, tp=None, magic=None, comment=None, deviation=10):
        """
        Place a trading order.

        :param symbol: Trading symbol (e.g., 'EURUSD').
        :param lot: Volume of the trade in lots.
        :param order_type: Type of the order (e.g., mt5.ORDER_TYPE_BUY).
        :param price: Price at which to execute the order.
        :param sl: Stop loss price.
        :param tp: Take profit price.
        :param deviation: Maximum price deviation in points.
        :return: OrderSendResult namedtuple.
        """
        if not self.connected:
            print("Not connected to MetaTrader 5 terminal.")
            return None

        # If price is not specified, use the current market price
        if price is None:
            symbol_info_tick = mt5.symbol_info_tick(symbol)
            if order_type == mt5.ORDER_TYPE_BUY:
                price = symbol_info_tick.ask
            elif order_type == mt5.ORDER_TYPE_SELL:
                price = symbol_info_tick.bid
            else:
                print("Invalid order type.")
                return None

        # Prepare the order request
        request = {
            "action": action,
            "symbol": symbol,
            "volume": lot,
            "type": order_type,
            "price": price,
            "sl": sl,
            "tp": tp,
            "deviation": deviation,
            "magic": magic,
            "comment": comment,
            "type_time": mt5.ORDER_TIME_GTC,  # Good till canceled
            "type_filling": mt5.ORDER_FILLING_RETURN,
        }

        # Send the order request
        result = mt5.order_send(request)
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            print(f"Order failed, retcode={result.retcode}")
        else:
            print(f"Order placed successfully, order ticket={result.order}")
        return result

    def symbol_info(self, symbol):
        """
        Retrieve information about a specific symbol.

        :param symbol: Trading symbol.
        :return: SymbolInfo namedtuple or None.
        """
        if not self.connected:
            print("Not connected to MetaTrader 5 terminal.")
            return None

        return mt5.symbol_info(symbol)


# symbol trade_tick_value
# account balance, currency