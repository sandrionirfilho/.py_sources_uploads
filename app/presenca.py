"""Uma só janela do Sources Uploads nesta sessão do Windows."""

from __future__ import annotations

import ctypes
from ctypes import wintypes

NOME_MUTEX = "Local\\BomFuturo.Automacao.SourcesUploads"
NOME_EVENTO = "Local\\BomFuturo.Automacao.SourcesUploads.Mostrar"
SYNCHRONIZE = 0x00100000
EVENT_MODIFY_STATE = 0x0002
ERROR_ALREADY_EXISTS = 183
WAIT_OBJECT_0 = 0

_evento_mostrar = None
_mutex = None


def _nucleo():
    nucleo = ctypes.WinDLL("kernel32", use_last_error=True)
    nucleo.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
    nucleo.CreateMutexW.restype = wintypes.HANDLE
    nucleo.OpenEventW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    nucleo.OpenEventW.restype = wintypes.HANDLE
    nucleo.CreateEventW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
    nucleo.CreateEventW.restype = wintypes.HANDLE
    nucleo.SetEvent.argtypes = [wintypes.HANDLE]
    nucleo.ResetEvent.argtypes = [wintypes.HANDLE]
    nucleo.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    nucleo.WaitForSingleObject.restype = wintypes.DWORD
    nucleo.CloseHandle.argtypes = [wintypes.HANDLE]
    return nucleo


def adquirir() -> bool:
    global _mutex
    nucleo = _nucleo()
    handle = nucleo.CreateMutexW(None, False, NOME_MUTEX)
    if not handle:
        return False
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        nucleo.CloseHandle(handle)
        return False
    _mutex = handle
    return True


def criar_evento_mostrar() -> None:
    global _evento_mostrar
    nucleo = _nucleo()
    _evento_mostrar = nucleo.CreateEventW(None, True, False, NOME_EVENTO)


def pedir_mostrar() -> None:
    import time

    nucleo = _nucleo()
    for _ in range(20):
        handle = nucleo.OpenEventW(EVENT_MODIFY_STATE, False, NOME_EVENTO)
        if handle:
            nucleo.SetEvent(handle)
            nucleo.CloseHandle(handle)
            return
        time.sleep(0.1)


def esperar_mostrar(parada, ao_sinal) -> None:
    nucleo = _nucleo()
    handle = _evento_mostrar
    if not handle:
        return
    while not parada.is_set():
        if nucleo.WaitForSingleObject(handle, 500) == WAIT_OBJECT_0:
            nucleo.ResetEvent(handle)
            ao_sinal()
