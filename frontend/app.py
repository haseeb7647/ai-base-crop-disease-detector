import streamlit as st
import requests

st.set_page_config(page_title="CropGuard AI", page_icon="🌿")

st.title("🌿 CropGuard AI")
st.write("Upload a crop leaf image to detect disease.")

uploaded_file = st.file_uploader(
    "Upload leaf image",
    type=["jpg", "jpeg", "png"]
)

if uploaded_file is not None:
    st.image(uploaded_file, caption="Uploaded image", width=300)

    if st.button("Detect Disease"):
        try:
            with st.spinner("Analyzing image..."):
                response = requests.post(
                    "http://127.0.0.1:8000/predict",
                    files={
                        "file": (
                            uploaded_file.name,
                            uploaded_file.getvalue(),
                            uploaded_file.type
                        )
                    },
                    timeout=120
                )

                response.raise_for_status()
                result = response.json()

            st.success("Prediction completed!")
            st.write("Disease:", result["disease"])
            st.metric(
                "Confidence",
                f'{result["confidence"] * 100:.2f}%'
            )

        except requests.exceptions.RequestException as e:
            st.error(f"API error: {e}")
