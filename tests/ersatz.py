"""Synchrone Prüfhilfen für die kompakte Standardbibliothek im portablen Paket."""
from contextlib import contextmanager
import os


@contextmanager
def substitute(obj, name, value):
    old = getattr(obj, name)
    try:
        setattr(obj, name, value)
        yield
    finally:
        setattr(obj, name, old)


@contextmanager
def environment(values):
    before = {key:os.environ.get(key) for key in values}
    try:
        os.environ.update(values)
        yield
    finally:
        for key, value in before.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
