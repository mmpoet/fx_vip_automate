class Symbol:

    def __init__(self):
        self.symbol = None
        self.resistance = []
        self.support = []
        self.stop_loss = None
        self.stop_loss_zone = None

    def add_support(self, support):
        self.support.append(support)

    def add_resistance(self, resistance):
        self.resistance.append(resistance)

    def add_order(self, order):
        if order.order_type == 'resistance':
            self.add_resistance(order)
        elif order.order_type == 'support':
            self.add_support(order)
        else:
            raise ValueError(f'Not valid order type: {order.order_type}')


class FXSymbol(Symbol):
    def __init__(self):
        super().__init__()
        self.stop_loss = 15
        self.stop_loss_zone = 20


class EurUsdEcn(FXSymbol):
    def __init__(self):
        super().__init__()
        self.symbol = 'EURUSD_ecn'


class GbpUsdEcn(FXSymbol):
    def __init__(self):
        super().__init__()
        self.symbol = 'GBPUSD_ecn'


class UsdJpyEcn(FXSymbol):
    def __init__(self):
        super().__init__()
        self.symbol = 'USDJPY_ecn'


class AudUsdEcn(FXSymbol):
    def __init__(self):
        super().__init__()
        self.symbol = 'AUDUSD_ecn'


class UsdCadEcn(FXSymbol):
    def __init__(self):
        super().__init__()
        self.symbol = 'USDCAD_ecn'


class EurGbpEcn(FXSymbol):
    def __init__(self):
        super().__init__()
        self.symbol = 'EURGBP_ecn'


class EurJpyEcn(FXSymbol):
    def __init__(self):
        super().__init__()
        self.symbol = 'EURJPY_ecn'


class XauUsdEcn(Symbol):
    def __init__(self):
        super().__init__()
        self.symbol = 'XAUUSD_ecn'
        self.stop_loss = 2500 # TODO fix the sl
        self.stop_loss_zone = 3000


TRADE_SYMBOLS = {
    'EURUSD': EurUsdEcn(),
    'GBPUSD': GbpUsdEcn(),
    'USDJPY': UsdJpyEcn(),
    'AUDUSD': AudUsdEcn(),
    'USDCAD': UsdCadEcn(),
    'EURGBP': EurGbpEcn(),
    'EURJPY': EurJpyEcn(),
    'XAUUSD': XauUsdEcn()
}
