"""Abre a janela na sessão de quem está logado depois da instalação silenciosa."""

from __future__ import annotations

import sys
import threading
from pathlib import Path

ARQUIVO = "reabrir.janela"
_WTS_ATIVA = 0


def marcar(dados: Path) -> None:
    dados.mkdir(parents=True, exist_ok=True)
    (dados / ARQUIVO).write_text("reabrir", encoding="utf-8")


def acompanhar(dados: Path, parada: threading.Event, registrar, abrir=None, intervalo: float = 5) -> None:
    if not (dados / ARQUIVO).is_file():
        return
    acao = abrir or _abrir_nas_sessoes
    threading.Thread(
        target=_esperar,
        args=(dados, parada, registrar, acao, intervalo),
        name="uploads-reabrir",
        daemon=True,
    ).start()


def _esperar(dados: Path, parada: threading.Event, registrar, abrir, intervalo: float) -> None:
    marcador = dados / ARQUIVO
    avisou = False
    while not parada.is_set():
        if not marcador.is_file():
            return
        try:
            abriu = bool(abrir())
        except OSError as erro:
            abriu = False
            if not avisou:
                avisou = True
                registrar("ERRO", f"não foi possível reabrir a janela: {erro}")
        if abriu:
            marcador.unlink(missing_ok=True)
            registrar("INFO", "programa colocado na bandeja")
            return
        if parada.wait(intervalo):
            return


def _executavel() -> str:
    if getattr(sys, "frozen", False):
        return str(Path(sys.executable).resolve())
    return ""


def _abrir_nas_sessoes() -> bool:
    executavel = _executavel()
    if not executavel or sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes

    classe = type(
        "WTS_SESSION_INFOW",
        (ctypes.Structure,),
        {"_fields_": [
            ("SessionId", wintypes.DWORD),
            ("pWinStationName", wintypes.LPWSTR),
            ("State", wintypes.DWORD),
        ]},
    )
    inicio = type(
        "STARTUPINFOW",
        (ctypes.Structure,),
        {"_fields_": [
            ("cb", wintypes.DWORD),
            ("lpReserved", wintypes.LPWSTR),
            ("lpDesktop", wintypes.LPWSTR),
            ("lpTitle", wintypes.LPWSTR),
            ("dwX", wintypes.DWORD),
            ("dwY", wintypes.DWORD),
            ("dwXSize", wintypes.DWORD),
            ("dwYSize", wintypes.DWORD),
            ("dwXCountChars", wintypes.DWORD),
            ("dwYCountChars", wintypes.DWORD),
            ("dwFillAttribute", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("wShowWindow", wintypes.WORD),
            ("cbReserved2", wintypes.WORD),
            ("lpReserved2", ctypes.POINTER(wintypes.BYTE)),
            ("hStdInput", wintypes.HANDLE),
            ("hStdOutput", wintypes.HANDLE),
            ("hStdError", wintypes.HANDLE),
        ]},
    )
    processo = type(
        "PROCESS_INFORMATION",
        (ctypes.Structure,),
        {"_fields_": [
            ("hProcess", wintypes.HANDLE),
            ("hThread", wintypes.HANDLE),
            ("dwProcessId", wintypes.DWORD),
            ("dwThreadId", wintypes.DWORD),
        ]},
    )
    nucleo = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi = ctypes.WinDLL("advapi32", use_last_error=True)
    sessoes_api = ctypes.WinDLL("wtsapi32", use_last_error=True)
    ambiente_api = ctypes.WinDLL("userenv", use_last_error=True)
    sessoes_api.WTSEnumerateSessionsW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        wintypes.DWORD,
        ctypes.POINTER(ctypes.POINTER(classe)),
        ctypes.POINTER(wintypes.DWORD),
    ]
    sessoes_api.WTSEnumerateSessionsW.restype = wintypes.BOOL
    sessoes_api.WTSQueryUserToken.argtypes = [wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    sessoes_api.WTSQueryUserToken.restype = wintypes.BOOL
    sessoes_api.WTSFreeMemory.argtypes = [wintypes.LPVOID]
    ambiente_api.CreateEnvironmentBlock.argtypes = [ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.BOOL]
    ambiente_api.CreateEnvironmentBlock.restype = wintypes.BOOL
    ambiente_api.DestroyEnvironmentBlock.argtypes = [ctypes.c_void_p]
    advapi.CreateProcessAsUserW.argtypes = [
        wintypes.HANDLE,
        wintypes.LPCWSTR,
        wintypes.LPWSTR,
        wintypes.LPVOID,
        wintypes.LPVOID,
        wintypes.BOOL,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.LPCWSTR,
        ctypes.POINTER(inicio),
        ctypes.POINTER(processo),
    ]
    advapi.CreateProcessAsUserW.restype = wintypes.BOOL
    nucleo.CloseHandle.argtypes = [wintypes.HANDLE]
    lista = ctypes.POINTER(classe)()
    quantidade = wintypes.DWORD()
    if not sessoes_api.WTSEnumerateSessionsW(0, 0, 1, ctypes.byref(lista), ctypes.byref(quantidade)):
        return False
    abriu = False
    try:
        for indice in range(quantidade.value):
            sessao = lista[indice]
            if sessao.State != _WTS_ATIVA or sessao.SessionId == 0:
                continue
            token = wintypes.HANDLE()
            if not sessoes_api.WTSQueryUserToken(sessao.SessionId, ctypes.byref(token)):
                continue
            try:
                if _criar_processo(advapi, ambiente_api, nucleo, inicio, processo, token, executavel):
                    abriu = True
            finally:
                nucleo.CloseHandle(token)
    finally:
        sessoes_api.WTSFreeMemory(lista)
    return abriu


def _criar_processo(advapi, ambiente_api, nucleo, inicio, processo, token, executavel: str) -> bool:
    import ctypes

    ambiente = ctypes.c_void_p()
    if not ambiente_api.CreateEnvironmentBlock(ctypes.byref(ambiente), token, False):
        ambiente = ctypes.c_void_p()
    partida = inicio()
    partida.cb = ctypes.sizeof(inicio)
    partida.lpDesktop = "winsta0\\default"
    partida.dwFlags = 1
    partida.wShowWindow = 0
    info = processo()
    comando = ctypes.create_unicode_buffer(f'"{executavel}" --oculto')
    flags = 0x00000400 | 0x01000000
    ok = advapi.CreateProcessAsUserW(
        token, executavel, comando, None, None, False, flags, ambiente, None, ctypes.byref(partida), ctypes.byref(info),
    )
    if not ok:
        ok = advapi.CreateProcessAsUserW(
            token, executavel, comando, None, None, False, 0x00000400, ambiente, None, ctypes.byref(partida), ctypes.byref(info),
        )
    if ambiente:
        ambiente_api.DestroyEnvironmentBlock(ambiente)
    if not ok:
        return False
    nucleo.CloseHandle(info.hProcess)
    nucleo.CloseHandle(info.hThread)
    return True
