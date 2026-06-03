"""
dashboard/app.py
────────────────
Interface Streamlit pour le tableau de bord de surveillance DevOps.
Se connecte au backend FastAPI à l'adresse http://localhost:8000.
"""

import time
import json
import asyncio
import httpx
import pandas as pd
import streamlit as st
import websockets

# ─── Configuration de la Page ────────────────────────────────────────────────

st.set_page_config(
    page_title="Tableau de bord de surveillance DevOps",
    page_icon="🖥️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ─── Paramètres / Configuration ──────────────────────────────────────────────

API_BASE = "http://localhost:8000"
DEFAULT_API_KEY = "devops-secret-key-123"

# ─── Configuration de la barre latérale (Sidebar) ────────────────────────────

with st.sidebar:
    st.title("⚙️ Paramètres")
    
    # Stockage de la clé API dans l'état de session (session_state)
    if "api_key" not in st.session_state:
        st.session_state.api_key = DEFAULT_API_KEY
        
    st.session_state.api_key = st.text_input(
        "Clé API",
        value=st.session_state.api_key,
        type="password",
        help="Utilisée pour authentifier les opérations d'écriture (enregistrement/suppression de serveurs)"
    )
    
    st.divider()
    
    # Sélecteur de mode de streaming
    st.subheader("📈 Mode de diffusion")
    stream_mode = st.selectbox(
        "Sélectionnez le mode",
        options=["WebSocket (Temps réel)", "Sondage HTTP (2s)"],
        index=0
    )
    
    st.divider()
    
    # Configuration des alertes (Stretch Goal 3)
    st.subheader("🚨 Seuils d'alerte")
    cpu_limit = st.slider("Seuil CPU (%)", 0, 100, 85)
    mem_limit = st.slider("Seuil Mémoire (%)", 0, 100, 90)
    
    if st.button("Mettre à jour les seuils"):
        try:
            r = httpx.post(
                f"{API_BASE}/alerts/config",
                json={"cpu_threshold": float(cpu_limit), "memory_threshold": float(mem_limit)},
                headers={"X-API-Key": st.session_state.api_key},
                timeout=3.0,
            )
            if r.status_code == 200:
                st.success("Seuils d'alerte mis à jour !")
            else:
                st.error(f"Erreur {r.status_code} : {r.text}")
        except Exception as e:
            st.error(f"Impossible de mettre à jour les seuils : {e}")

# ─── Récupérateurs de Données (Fetchers) ──────────────────────────────────────

@st.cache_data(ttl=2)
def fetch_metrics_http() -> dict:
    """
    Récupère les métriques système en direct via HTTP (mise en cache de 2s).
    """
    try:
        r = httpx.get(f"{API_BASE}/metrics", timeout=2.0)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return {"error": str(e)}

@st.cache_data(ttl=5)
def fetch_servers(api_key: str) -> list[dict] | str:
    """
    Récupère la liste des serveurs surveillés (mise en cache de 5s).
    """
    try:
        r = httpx.get(f"{API_BASE}/servers", timeout=3.0)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return str(e)

# ─── Assistants de mise en forme ──────────────────────────────────────────────

def colour_status(row):
    """
    Colore les serveurs selon leur statut de santé.
    - UP -> Vert
    - DEGRADED -> Orange/Ambre
    - DOWN -> Rouge
    - Par défaut/Inconnu -> Gris
    """
    status_val = str(row["status"]).upper()
    if status_val == "UP":
        color = "background-color: rgba(40, 167, 69, 0.2); color: #155724;"
    elif status_val == "DEGRADED":
        color = "background-color: rgba(255, 193, 7, 0.2); color: #856404;"
    elif status_val == "DOWN":
        color = "background-color: rgba(220, 53, 69, 0.2); color: #721c24;"
    else:
        color = "background-color: rgba(108, 117, 125, 0.2); color: #383d41;"
    return [color] * len(row)

# ─── Contenu Principal ────────────────────────────────────────────────────────

st.title("🖥️ Tableau de bord de surveillance DevOps")
st.caption("Métriques système en direct & surveillance de la santé des nœuds distants")

tab_metrics, tab_servers = st.tabs(["📊 Métriques Système", "🗄️ Liste & Gestion des Serveurs"])

# Initialisation de l'historique dans l'état de session si manquant
if "history" not in st.session_state:
    st.session_state.history = []

# ─── ONGLETS 1 : Métriques Système ────────────────────────────────────────────
with tab_metrics:
    placeholder = st.empty()
    
    if stream_mode == "WebSocket (Temps réel)":
        # Boucle de streaming WebSocket (Stretch Goal 4)
        async def run_ws_stream():
            ws_base = API_BASE.replace("http://", "ws://").replace("https://", "wss://")
            ws_url = f"{ws_base}/ws/metrics"
            
            try:
                async with websockets.connect(ws_url) as ws:
                    while True:
                        raw = await ws.recv()
                        data = json.loads(raw)
                        
                        # Ajout à l'historique
                        st.session_state.history.append({
                            "Temps": pd.Timestamp.now(),
                            "CPU (%)": data["cpu_percent"],
                            "Mémoire (%)": data["memory_percent"]
                        })
                        # Limitation aux 60 dernières entrées
                        if len(st.session_state.history) > 60:
                            st.session_state.history.pop(0)
                            
                        df = pd.DataFrame(st.session_state.history).set_index("Temps")
                        
                        # Rendu dans le conteneur temporaire
                        with placeholder.container():
                            # Tuiles de métriques
                            c1, c2, c3, c4 = st.columns(4)
                            c1.metric("Utilisation CPU", f"{data['cpu_percent']:.1f}%")
                            
                            mem_used = data.get("memory_used_gb", 0.0)
                            mem_total = data.get("memory_total_gb", 0.0)
                            c2.metric("Utilisation Mémoire", f"{data['memory_percent']:.1f}%", f"{mem_used:.1f} / {mem_total:.1f} Go")
                            
                            c3.metric("Utilisation Disque", f"{data['disk_percent']:.1f}%")
                            
                            # Badge d'alerte (Stretch Goal 3)
                            alert_active = data.get("alert", False)
                            if alert_active:
                                c4.metric("Statut d'Alerte", "🚨 Active", delta="Seuil dépassé", delta_color="inverse")
                            else:
                                c4.metric("Statut d'Alerte", "🟢 Normal", delta="Stable")
                            
                            # Notification d'avertissement
                            if alert_active:
                                details = data.get("alert_details", {})
                                alerts_triggered = []
                                if details.get("cpu_exceeded"):
                                    alerts_triggered.append(f"Le CPU dépasse le seuil de {cpu_limit}%")
                                if details.get("memory_exceeded"):
                                    alerts_triggered.append(f"La mémoire dépasse le seuil de {mem_limit}%")
                                st.error(f"🚨 ALERTE : {' et '.join(alerts_triggered)} !")
                            
                            # Section des métriques réseau (Stretch Goal 2)
                            net_sent_mb = data.get("net_bytes_sent", 0) / (1024 * 1024)
                            net_recv_mb = data.get("net_bytes_recv", 0) / (1024 * 1024)
                            st.info(f"🌐 **Données réseau transférées** | Envoyées : **{net_sent_mb:.2f} Mo** | Reçues : **{net_recv_mb:.2f} Mo**")
                            
                            # Graphique temporel
                            st.subheader("Tendance CPU & Mémoire (60 dernières captures)")
                            st.line_chart(df, height=300)
            except Exception as e:
                with placeholder.container():
                    st.error(f"Impossible de se connecter au WebSocket à {ws_url}. Nouvel essai...")
                    st.info("Assurez-vous que le backend FastAPI est en cours d'exécution.")
                await asyncio.sleep(2)
                
        # Exécution du récepteur WebSocket dans un bloc asyncio
        try:
            asyncio.run(run_ws_stream())
        except Exception as e:
            # Capture les exceptions de relancement de Streamlit
            pass

    else:
        # Mode Sondage (Polling)
        while True:
            data = fetch_metrics_http()
            if "error" in data:
                with placeholder.container():
                    st.error(f"Erreur de connexion à l'API : {data['error']}")
                    st.info("Vérifiez que votre API s'exécute localement sur le port 8000.")
            else:
                # Ajout à l'historique
                st.session_state.history.append({
                    "Temps": pd.Timestamp.now(),
                    "CPU (%)": data["cpu_percent"],
                    "Mémoire (%)": data["memory_percent"]
                })
                # Limitation aux 60 dernières entrées
                if len(st.session_state.history) > 60:
                    st.session_state.history.pop(0)
                    
                df = pd.DataFrame(st.session_state.history).set_index("Temps")
                
                with placeholder.container():
                    c1, c2, c3, c4 = st.columns(4)
                    c1.metric("Utilisation CPU", f"{data['cpu_percent']:.1f}%")
                    
                    mem_used = data.get("memory_used_gb", 0.0)
                    mem_total = data.get("memory_total_gb", 0.0)
                    c2.metric("Utilisation Mémoire", f"{data['memory_percent']:.1f}%", f"{mem_used:.1f} / {mem_total:.1f} Go")
                    
                    c3.metric("Utilisation Disque", f"{data['disk_percent']:.1f}%")
                    c4.metric("Mode Sondage", "⏱ Sondage HTTP 2s")
                    
                    # Section des métriques réseau (Stretch Goal 2)
                    net_sent_mb = data.get("net_bytes_sent", 0) / (1024 * 1024)
                    net_recv_mb = data.get("net_bytes_recv", 0) / (1024 * 1024)
                    st.info(f"🌐 **Données réseau transférées** | Envoyées : **{net_sent_mb:.2f} Mo** | Reçues : **{net_recv_mb:.2f} Mo**")
                    
                    # Graphique temporel
                    st.subheader("Tendance CPU & Mémoire (60 dernières captures)")
                    st.line_chart(df, height=300)
                    
            time.sleep(2)
            st.rerun()

# ─── ONGLETS 2 : Liste & Gestion des Serveurs ─────────────────────────────────
with tab_servers:
    # Récupération de tous les serveurs
    servers = fetch_servers(st.session_state.api_key)
    
    col_left, col_right = st.columns([2, 1])
    
    with col_left:
        st.subheader("📊 Nœuds surveillés")
        if isinstance(servers, str):
            st.error(f"Erreur lors de la récupération des serveurs : {servers}")
        elif not servers:
            st.info("Aucun serveur enregistré pour le moment. Utilisez le formulaire pour en ajouter un !")
        else:
            df = pd.DataFrame(servers)
            # S'assure d'avoir les bonnes colonnes et le bon format
            df_display = df[["id", "name", "host", "port", "status"]]
            # Style les colonnes par rapport au statut
            styled_df = df_display.style.apply(colour_status, axis=1)
            
            st.dataframe(
                styled_df,
                use_container_width=True,
                hide_index=True
            )
            
            # Actions Interactives sur les Serveurs (Vérification de santé & Suppression)
            st.divider()
            
            act_col1, act_col2 = st.columns(2)
            
            with act_col1:
                st.subheader("⚡ Vérification rapide")
                server_options = {s["id"]: f"{s['name']} ({s['host']}:{s['port']})" for s in servers}
                selected_check_id = st.selectbox(
                    "Sélectionnez le serveur à tester",
                    options=list(server_options.keys()),
                    format_func=lambda x: server_options[x],
                    key="probe_server_select"
                )
                
                if st.button("Déclencher la vérification", use_container_width=True):
                    try:
                        r = httpx.post(f"{API_BASE}/servers/{selected_check_id}/check", timeout=3.0)
                        if r.status_code == 200:
                            st.success(f"Vérification de santé déclenchée ! {r.json().get('message')}")
                            # Invalider le cache des serveurs
                            st.cache_data.clear()
                            time.sleep(0.5) # Donne une seconde au pollueur de finir
                            st.rerun()
                        else:
                            st.error(f"Erreur : {r.status_code} - {r.text}")
                    except Exception as e:
                        st.error(f"La requête a échoué : {e}")
                        
            with act_col2:
                st.subheader("🗑 Supprimer le nœud")
                selected_delete_id = st.selectbox(
                    "Sélectionnez le serveur à supprimer",
                    options=list(server_options.keys()),
                    format_func=lambda x: server_options[x],
                    key="delete_server_select"
                )
                
                if st.button("Supprimer le serveur", type="primary", use_container_width=True):
                    try:
                        r = httpx.delete(
                            f"{API_BASE}/servers/{selected_delete_id}",
                            headers={"X-API-Key": st.session_state.api_key},
                            timeout=3.0
                        )
                        if r.status_code == 204:
                            st.success("Serveur supprimé avec succès !")
                            st.cache_data.clear()
                            time.sleep(0.5)
                            st.rerun()
                        else:
                            st.error(f"Erreur {r.status_code} : {r.text}")
                    except Exception as e:
                        st.error(f"La requête a échoué : {e}")
                        
    with col_right:
        st.subheader("➕ Ajouter un serveur")
        with st.form("add_server_form", clear_on_submit=True):
            name = st.text_input("Nom du serveur", placeholder="ex. database-staging")
            host = st.text_input("Hôte (IP/Domaine)", value="localhost", placeholder="ex. 192.168.1.100")
            port = st.number_input("Port", min_value=1, max_value=65535, value=8000)
            
            submitted = st.form_submit_button("Enregistrer le nœud", use_container_width=True)
            
        if submitted:
            if not name or not host:
                st.error("Le nom du serveur et l'hôte sont requis.")
            else:
                try:
                    payload = {"name": name, "host": host, "port": int(port)}
                    r = httpx.post(
                        f"{API_BASE}/servers",
                        json=payload,
                        headers={"X-API-Key": st.session_state.api_key},
                        timeout=4.0
                    )
                    if r.status_code == 201:
                        st.success(f"Serveur '{name}' enregistré avec succès !")
                        st.cache_data.clear()
                        time.sleep(0.5)
                        st.rerun()
                    else:
                        st.error(f"L'enregistrement a échoué ({r.status_code}) : {r.text}")
                except Exception as e:
                    st.error(f"Échec de soumission : {e}")
