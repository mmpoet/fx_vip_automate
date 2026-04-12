import logging

import MetaTrader5 as mt5

logger = logging.getLogger(__name__)


class MT5Trader:
    def __init__(self, login=None, password=None, server=None, path=None):
        self.login = login
        self.password = password
        self.server = server
        self.path = path
        self.connected = False

    def connect(self):
        if not mt5.initialize(path=self.path, login=self.login, password=self.password, server=self.server):
            logger.error("MT5 initialize() failed with error %s", mt5.last_error())
            return False

        self.connected = True
        logger.info("Connected to MetaTrader 5 server %s", self.server)
        return True

    def disconnect(self):
        mt5.shutdown()
        self.connected = False
        logger.info("Disconnected from MetaTrader 5")

    def get_account_info(self):
        if self.connected:
            return mt5.account_info()

        logger.warning("Account info requested before MT5 connection was established")
        return None

    def place_order(
        self,
        action,
        symbol,
        lot,
        order_type,
        price=None,
        sl=None,
        tp=None,
        magic=None,
        comment=None,
        deviation=10,
    ):
        if not self.connected:
            logger.warning("Order placement requested before MT5 connection was established")
            return None

        if price is None:
            symbol_info_tick = mt5.symbol_info_tick(symbol)
            if order_type == mt5.ORDER_TYPE_BUY:
                price = symbol_info_tick.ask
            elif order_type == mt5.ORDER_TYPE_SELL:
                price = symbol_info_tick.bid
            else:
                logger.error("Unsupported market order type %s for symbol %s", order_type, symbol)
                return None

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
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_RETURN,
        }

        logger.debug("Sending MT5 order request for %s: %s", symbol, request)
        result = mt5.order_send(request)
        if result is None:
            logger.error("MT5 order_send returned None for %s", symbol)
            return None

        if result.retcode != mt5.TRADE_RETCODE_DONE:
            logger.error("Order failed for %s with retcode=%s", symbol, result.retcode)
        else:
            logger.info("Order placed successfully for %s, ticket=%s", symbol, result.order)
        return result

    def symbol_info(self, symbol):
        if not self.connected:
            logger.warning("Symbol info requested before MT5 connection was established")
            return None

        return mt5.symbol_info(symbol)

    def cancel_all_pending_orders(self):
        if not self.connected:
            logger.warning("Pending order cancellation requested before MT5 connection was established")
            return {"cancelled": [], "failed": []}

        pending_orders = mt5.orders_get()
        if pending_orders is None:
            logger.error("MT5 orders_get() failed with error %s", mt5.last_error())
            return {"cancelled": [], "failed": []}

        if not pending_orders:
            logger.info("No pending orders found to cancel")
            return {"cancelled": [], "failed": []}

        summary = {"cancelled": [], "failed": []}
        logger.info("Cancelling %s pending orders", len(pending_orders))
        for order in pending_orders:
            request = {
                "action": mt5.TRADE_ACTION_REMOVE,
                "order": order.ticket,
                "symbol": order.symbol,
                "comment": "Cancelled by fx_vip_automate",
            }

            logger.debug("Sending cancellation request for pending order %s on %s", order.ticket, order.symbol)
            result = mt5.order_send(request)
            if result is None:
                logger.error("MT5 order_send returned None while cancelling ticket=%s", order.ticket)
                summary["failed"].append(order.ticket)
                continue

            if result.retcode != mt5.TRADE_RETCODE_DONE:
                logger.error(
                    "Failed to cancel pending order %s on %s with retcode=%s",
                    order.ticket,
                    order.symbol,
                    result.retcode,
                )
                summary["failed"].append(order.ticket)
                continue

            logger.info("Cancelled pending order %s on %s", order.ticket, order.symbol)
            summary["cancelled"].append(order.ticket)

        return summary
