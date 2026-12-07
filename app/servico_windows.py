"""Serviço do Windows. A escuta dos uploads segue sem usuário logado.

O Gerenciador de Controle de Serviços inicia SourcesUploads.exe --servico.
O nome interno registrado no Windows é SourcesUploads.
"""

from __future__ import annotations

import ctypes
import os
import sys
import threading
import time
from ctypes import wintypes

from app.config import pasta_dados
from app.recursos import pasta_projeto

NOME_SERVICO = "SourcesUploads"

SERVICE_WIN32_OWN_PROCESS = 0x00000010
SERVICE_STOPPED = 0x00000001
SERVICE_START_PENDING = 0x00000002
SERVICE_STOP_PENDING = 0x00000003
SERVICE_RUNNING = 0x00000004
SERVICE_ACCEPT_STOP = 0x00000001
SERVICE_ACCEPT_SHUTDOWN = 0x00000004
SERVICE_CONTROL_STOP = 0x00000001
SERVICE_CONTROL_SHUTDOWN = 0x00000005
ERROR_FAILED_SERVICE_CONTROLLER_CONNECT = 1063
SC_MANAGER_CONNECT = 0x0001
SERVICE_QUERY_STATUS = 0x0004

_advapi = ctypes.WinDLL("advapi32", use_last_error=True)


class SERVICE_STATUS(ctypes.Structure):
    _fields_ = [
        ("dwServiceType", wintypes.DWORD),
        ("dwCurrentState", wintypes.DWORD),
        ("dwControlsAccepted", wintypes.DWORD),
        ("dwWin32ExitCode", wintypes.DWORD),
        ("dwServiceSpecificExitCode", wintypes.DWORD),
        ("dwCheckPoint", wintypes.DWORD),
        ("dwWaitHint", wintypes.DWORD),
    ]


_SERVICO_PRINCIPAL = ctypes.WINFUNCTYPE(None, wintypes.DWORD, ctypes.POINTER(wintypes.LPWSTR))
_CONTROLE = ctypes.WINFUNCTYPE(wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.LPVOID)


class SERVICE_TABLE_ENTRYW(ctypes.Structure):
    _fields_ = [
        ("lpServiceName", wintypes.LPWSTR),
        ("lpServiceProc", _SERVICO_PRINCIPAL),
    ]


_advapi.StartServiceCtrlDispatcherW.argtypes = [ctypes.POINTER(SERVICE_TABLE_ENTRYW)]
_advapi.StartServiceCtrlDispatcherW.restype = wintypes.BOOL
_advapi.RegisterServiceCtrlHandlerExW.argtypes = [wintypes.LPCWSTR, _CONTROLE, wintypes.LPVOID]
_advapi.RegisterServiceCtrlHandlerExW.restype = wintypes.HANDLE
_advapi.SetServiceStatus.argtypes = [wintypes.HANDLE, ctypes.POINTER(SERVICE_STATUS)]
_advapi.SetServiceStatus.restype = wintypes.BOOL
_advapi.OpenSCManagerW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD]
_advapi.OpenSCManagerW.restype = wintypes.HANDLE
_advapi.OpenServiceW.argtypes = [wintypes.HANDLE, wintypes.LPCWSTR, wintypes.DWORD]
_advapi.OpenServiceW.restype = wintypes.HANDLE
_advapi.QueryServiceStatus.argtypes = [wintypes.HANDLE, ctypes.POINTER(SERVICE_STATUS)]
_advapi.QueryServiceStatus.restype = wintypes.BOOL
_advapi.CloseServiceHandle.argtypes = [wintypes.HANDLE]
_advapi.CloseServiceHandle.restype = wintypes.BOOL

_controle_ref = None
_principal_ref = None
_tabela = None
_status_handle = None
_ponto = 0
_motor = None
_pedido_parada = threading.Event()
_consulta_em = 0.0
_consulta_valor = False


def servico_windows_ativo() -> bool:
    global _consulta_em, _consulta_valor
    agora = time.monotonic()
    if agora - _consulta_em < 1:
        return _consulta_valor
    _consulta_valor = _servico_em_atividade()
    _consulta_em = agora
    return _consulta_valor


def _servico_em_atividade() -> bool:
    if sys.platform != "win32":
        return False
    gerente = _advapi.OpenSCManagerW(None, None, SC_MANAGER_CONNECT)
    if not gerente:
        return False
    try:
        servico = _advapi.OpenServiceW(gerente, NOME_SERVICO, SERVICE_QUERY_STATUS)
        if not servico:
            return False
        try:
            estado = SERVICE_STATUS()
            if not _advapi.QueryServiceStatus(servico, ctypes.byref(estado)):
                return False
            return estado.dwCurrentState != SERVICE_STOPPED
        finally:
            _advapi.CloseServiceHandle(servico)
    finally:
        _advapi.CloseServiceHandle(gerente)


def main() -> None:
    os.chdir(pasta_projeto())
    if _despachar():
        return
    if ctypes.get_last_error() != ERROR_FAILED_SERVICE_CONTROLLER_CONNECT:
        return
    from app.motor import Motor

    motor = Motor(pasta_dados())
    try:
        motor.executar()
    except KeyboardInterrupt:
        motor.parar()


def _despachar() -> bool:
    global _principal_ref, _tabela
    _principal_ref = _SERVICO_PRINCIPAL(_servico_principal)
    _tabela = (SERVICE_TABLE_ENTRYW * 2)()
    _tabela[0].lpServiceName = NOME_SERVICO
    _tabela[0].lpServiceProc = _principal_ref
    _tabela[1].lpServiceName = None
    _tabela[1].lpServiceProc = ctypes.cast(None, _SERVICO_PRINCIPAL)
    return bool(_advapi.StartServiceCtrlDispatcherW(_tabela))


def _servico_principal(_argc, _argv) -> None:
    global _status_handle, _controle_ref, _motor
    try:
        _controle_ref = _CONTROLE(_ao_controle)
        _status_handle = _advapi.RegisterServiceCtrlHandlerExW(NOME_SERVICO, _controle_ref, None)
        if not _status_handle:
            return
        _reportar(SERVICE_START_PENDING, aceita=0, espera=5000)
        from app.motor import Motor

        _motor = Motor(pasta_dados())
        if _pedido_parada.is_set():
            _motor.parar()
        else:
            _reportar(SERVICE_RUNNING, aceita=SERVICE_ACCEPT_STOP | SERVICE_ACCEPT_SHUTDOWN, espera=0)
            from app.reabrir import acompanhar

            def registrar(nivel: str, mensagem: str) -> None:
                from app.log import registrar as gravar

                gravar(pasta_dados() / "logs", nivel, mensagem)

            acompanhar(pasta_dados(), _pedido_parada, registrar)
            try:
                _motor.executar()
            finally:
                _motor.parar()
    except Exception as erro:
        try:
            from app.log import registrar

            registrar(pasta_dados() / "logs", "ERRO", f"serviço interrompido: {erro}")
        except OSError:
            pass
    finally:
        _reportar(SERVICE_STOPPED, aceita=0, espera=0)


def _ao_controle(controle, _evento, _dados, _contexto):
    if controle in (SERVICE_CONTROL_STOP, SERVICE_CONTROL_SHUTDOWN):
        _reportar(SERVICE_STOP_PENDING, aceita=0, espera=30000)
        _pedido_parada.set()
        motor = _motor
        if motor is not None:
            motor.parar()
    return 0


def _reportar(estado: int, aceita: int, espera: int) -> None:
    global _ponto
    if not _status_handle:
        return
    if estado in (SERVICE_START_PENDING, SERVICE_STOP_PENDING):
        _ponto += 1
    else:
        _ponto = 0
    status = SERVICE_STATUS(
        SERVICE_WIN32_OWN_PROCESS,
        estado,
        aceita,
        0,
        0,
        _ponto,
        espera,
    )
    _advapi.SetServiceStatus(_status_handle, ctypes.byref(status))
