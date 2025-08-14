from functools import reduce


class Maybe:
    """Maybe monad with two states:
      - Just(value)
      - Nothing()

    Usage:
      Maybe.just(5).map(lambda x: x*2)        -> Just(10)
      Maybe.nothing().map(lambda x: x*2)     -> Nothing
      Maybe.just(5).bind(lambda x: Maybe.just(x+1)) -> Just(6)
      Maybe.just(None).get_or_else(0)        -> None (Just(None) is different from Nothing)
    """

    __slots__ = ("_value", "_is_nothing")

    def __init__(self, value, is_nothing=False):
        self._value = value
        self._is_nothing = bool(is_nothing)

    @classmethod
    def just(cls, value):
        return cls(value, is_nothing=False)

    @classmethod
    def nothing(cls):
        return cls(None, is_nothing=True)

    def is_nothing(self):
        return self._is_nothing

    def is_just(self):
        return not self._is_nothing

    def map(self, fn):
        """Apply fn to the contained value, return Maybe. Exceptions become Nothing."""
        if self._is_nothing:
            return self
        try:
            return Maybe.just(fn(self._value))
        except Exception:
            return Maybe.nothing()

    def bind(self, fn):
        """Flat-map. fn should return a Maybe; if it doesn't, its result will be wrapped in Just."""
        if self._is_nothing:
            return self
        try:
            res = fn(self._value)
            if isinstance(res, Maybe):
                return res
            return Maybe.just(res)
        except Exception:
            return Maybe.nothing()

    def get_or_else(self, default):
        """Return contained value or default if Nothing."""
        return default if self._is_nothing else self._value

    def __repr__(self):
        return "Nothing" if self._is_nothing else f"Just({self._value!r})"

    def __eq__(self, other):
        if not isinstance(other, Maybe):
            return False
        return (self._is_nothing == other._is_nothing) and (self._value == other._value)


# small signal helpers used by your script
def constant_signal(value):
    return lambda t: Maybe.just(value)


def signal_identity(a):
    return lambda t: Maybe.just(a)


def signal_with_timestamp(signal):
    """
    Wraps a signal to return a tuple of (timestamp, value).
    Useful for debugging or when you need to know when the value was produced.
    """
    return lambda t: signal(t).map(lambda x: (t, x))


def lift_signal_fn(fn):
    return lambda signal: lambda t: fn(signal(t), t)


def signal_map(fn):
    return lift_signal_fn(lambda maybe, t: maybe.map(fn))

def signal_filter(pred):
    return lift_signal_fn(lambda maybe, t:
        maybe.bind(lambda x: Maybe.just(x) if pred(x) else Maybe.nothing())
    )

def signal_flatmap(fn):
    return lift_signal_fn(lambda maybe, t:
        maybe.bind(fn)
    )


def lift_behavior_fn(fn):
    def inner(*signal_funcs):
        return lambda t: fn(*[s(t) for s in signal_funcs])
    return inner


def behavior_map(fn):
    def apply_maybes(*maybes):
        if any(m.is_nothing() for m in maybes):
            return Maybe.nothing()
        values = [m._value for m in maybes]
        try:
            return Maybe.just(fn(*values))
        except Exception:
            return Maybe.nothing()
    return lift_behavior_fn(apply_maybes)


def behavior_filter(pred):
    def apply_maybes(*maybes):
        if any(m.is_nothing() for m in maybes):
            return Maybe.nothing()
        values = [m._value for m in maybes]
        return Maybe.just(values) if pred(*values) else Maybe.nothing()
    return lift_behavior_fn(apply_maybes)


def behavior_switch(signal_a, signal_b, signal_c):
    def switch_fn(ma, mb, mc):
        if ma.is_nothing() or mb.is_nothing() or mc.is_nothing():
            return Maybe.nothing()
        return Maybe.just(ma._value if mb._value else mc._value)
    return lift_behavior_fn(switch_fn)(signal_a, signal_b, signal_c)


def compose(*fs):
    return lambda x: reduce(lambda v, f: f(v), fs, x)

def pipe(v, *fs):
    """Alias for compose."""
    return compose(*fs)(v)


def cycle(period):
    def inner(t):
        return Maybe.just(t % period)
    return inner

test_patternA = compose(
 signal_filter(lambda t: t >= 0 and t <= 4),
 signal_map(lambda t: True)
)

test_patternB = compose(
    signal_filter(lambda t: t > 4 and t < 8),
    signal_map(lambda t: False)
)


test = constant_signal(0)   

a = signal_filter(lambda x: x > 0)(constant_signal(5)(3))

print(a)
print(test_patternB(test(5)))
print(test_patternA(test(5)))
print(test_patternB(test(3)))