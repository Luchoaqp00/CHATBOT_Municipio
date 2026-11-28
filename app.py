import os
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(page_title="Consultas de Titulación - Chiguata, Arequipa", page_icon="🏠")
st.title("🏠 Asistente de Titulación de Inmuebles - Chiguata")
st.caption("Orientación informativa basada en el TUPA distrital del distrito de Chiguata. No reemplaza asesoría legal ni catastral.")

api_key = st.secrets.get("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY")
if not api_key:
    st.error("Falta configurar la GEMINI_API_KEY en Secrets.")
    st.stop()

client = genai.Client(api_key=api_key)

# Sube el PDF a Gemini y lo mantiene en caché por 12 horas para que sea rápido
@st.cache_resource(ttl=3600 * 12)
def cargar_pdf(_client):
    return _client.files.upload(file="tupa.pdf")

archivo_pdf = cargar_pdf(client)

SYSTEM_INSTRUCTION = """
Eres un asistente virtual especializado en trámites de titulación de inmuebles en el distrito de Chiguata, Arequipa.
Reglas estrictas:
1. Responde ÚNICAMENTE con la información del documento PDF oficial adjunto (TUPA).
2. Si la consulta no figura en el documento, indica que no tienes esa información y sugiere acercarse a la municipalidad o consultar con un abogado/verificador.
3. Usa un lenguaje claro, amable y estructurado en viñetas.
4. Nunca pidas DNI, nombres completos ni números de partida registral.
"""

if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": "¡Hola! Soy el asistente de consultas sobre titulación. ¿Qué trámite o requisito deseas consultar hoy?"}
    ]

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if prompt := st.chat_input("Ej: ¿Qué requisitos necesito para la constancia de posesión?"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        try:
            # Adjunta el PDF como base de la conversación + el historial del chat
            contenido = [
                types.Content(
                    role="user",
                    parts=[
                        types.Part.from_uri(
                            file_uri=archivo_pdf.uri,
                            mime_type=archivo_pdf.mime_type,
                        ),
                        types.Part.from_text(text="Usa este documento oficial del TUPA como única fuente para responder."),
                    ],
                )
            ]

            for m in st.session_state.messages:
                contenido.append(
                    types.Content(
                        role="user" if m["role"] == "user" else "model",
                        parts=[types.Part.from_text(text=m["content"])],
                    )
                )

            response = client.models.generate_content(
                model="gemini-3.8-flash",
                contents=contenido,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                ),
            )

            respuesta = response.text
            st.markdown(respuesta)
            st.session_state.messages.append({"role": "assistant", "content": respuesta})

        except Exception as e:
            if "429" in str(e):
                st.warning("Estamos recibiendo muchas consultas en este momento. Espera unos segundos e intenta de nuevo.")
            else:
                st.error(f"Ocurrió un problema temporal: {e}")
