

class MissingHints(Exception):
    """The interfacer couldn't bind every required prototype parameter to the function.
    """


class TooManyBlindBinds(Exception):
    """Too many BlindBinds in the given prototype
    """
