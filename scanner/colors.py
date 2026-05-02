class Colors:
    G = '\033[32m'
    R = '\033[31m'
    B = '\033[34m'
    Y = '\033[33m'
    C = '\033[36m'
    BOLD = '\033[1m'
    RST = '\033[0m'

    @staticmethod
    def disable():
        for attr in ['G', 'R', 'B', 'Y', 'C', 'BOLD', 'RST']:
            setattr(Colors, attr, '')
