"""
tests/test_poller.py
────────────────────
Tests unitaires pour les fonctions du pollueur de santé en arrière-plan.
"""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
import httpx

from api.models import Server
from api.poller import poll_server, run_poll_loop

@pytest.mark.asyncio
async def test_poll_server_up():
    """
    Teste poll_server lorsque le point de terminaison renvoie 200 OK.
    """
    store = {1: Server(id=1, name="test", host="127.0.0.1", port=8000, status="unknown")}
    
    # Mock de httpx.AsyncClient.get
    mock_response = MagicMock()
    mock_response.status_code = 200
    
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_response
        await poll_server(1, "http://127.0.0.1:8000", store)
        
        assert store[1].status == "UP"
        mock_get.assert_called_once_with("http://127.0.0.1:8000/health")


@pytest.mark.asyncio
async def test_poll_server_degraded():
    """
    Teste poll_server lorsque le point de terminaison renvoie un code non-200.
    """
    store = {1: Server(id=1, name="test", host="127.0.0.1", port=8000, status="unknown")}
    
    mock_response = MagicMock()
    mock_response.status_code = 500
    
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_response
        await poll_server(1, "http://127.0.0.1:8000", store)
        
        assert store[1].status == "DEGRADED"


@pytest.mark.asyncio
async def test_poll_server_down():
    """
    Teste poll_server lorsqu'il y a une erreur de connexion.
    """
    store = {1: Server(id=1, name="test", host="127.0.0.1", port=8000, status="unknown")}
    
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.side_effect = httpx.ConnectError("Connection refused")
        await poll_server(1, "http://127.0.0.1:8000", store)
        
        assert store[1].status == "DOWN"


@pytest.mark.asyncio
async def test_run_poll_loop_cancellation():
    """
    Vérifie que run_poll_loop déclenche bien poll_server et s'annule proprement.
    """
    store = {1: Server(id=1, name="test", host="127.0.0.1", port=8000, status="unknown")}
    
    with patch("api.poller.poll_server", new_callable=AsyncMock) as mock_poll:
        task = asyncio.create_task(run_poll_loop(store, interval=0.1))
        
        # Laisse le s'exécuter brièvement pour faire au moins un cycle
        await asyncio.sleep(0.15)
        
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
            
        assert mock_poll.called
