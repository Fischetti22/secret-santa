"""Streamlit interface for the family Secret Santa draw."""

from __future__ import annotations

import hmac
import os

import streamlit as st

from secret_santa import (
    PARTICIPANTS,
    STATE_FILE,
    StateStorageError,
    load_state,
    new_state,
    record_existing_draw,
    reveal_draw,
    update_state,
)

PORTUGUESE = {
    "Gift budget: please keep gifts at **$65 or less**.": (
        "Orçamento para presentes: mantenha os presentes em **até $65**."
    ),
    "Draw a name": "Sortear um nome",
    "Add Wishlist": "Adicionar lista de desejos",
    "Choose your name, then tell us whether you already drew a name.": (
        "Escolha seu nome e diga se você já sorteou alguém."
    ),
    "Your name": "Seu nome",
    "Choose your name": "Escolha seu nome",
    "Did you already draw a name?": "Você já sorteou alguém?",
    "No": "Não",
    "Yes": "Sim",
    "Who did you draw?": "Quem você sorteou?",
    "Type their first name": "Digite o primeiro nome da pessoa",
    "Record my existing draw": "Registrar meu sorteio existente",
    "Please enter one of the family members' names.": (
        "Digite o nome de um dos membros da família."
    ),
    "Your existing draw was recorded. You are no longer in the draw bank.": (
        "Seu sorteio existente foi registrado. Seu nome não está mais disponível."
    ),
    "Reveal my Secret Santa": "Revelar meu Amigo Secreto",
    "Your Secret Santa is: **{recipient}**": (
        "Seu Amigo Secreto é: **{recipient}**"
    ),
    "Please keep this secret and close this page when you are done.": (
        "Mantenha isso em segredo e feche esta página quando terminar."
    ),
    "{name}'s wishlist": "Lista de desejos de {name}",
    "{name} has not added a wishlist yet.": (
        "{name} ainda não adicionou uma lista de desejos."
    ),
    "Everyone has received their Secret Santa!": (
        "Todos já receberam seu Amigo Secreto!"
    ),
    "Add as many gift ideas as you like. Please keep each idea at **$65 or less**.": (
        "Adicione quantas ideias de presentes quiser. Mantenha cada item em **até $65**."
    ),
    "Item description": "Descrição do item",
    "Example: Cozy blanket, blue, available at Target": (
        "Exemplo: Cobertor confortável, azul, disponível na Target"
    ),
    "Add item to wishlist": "Adicionar item à lista de desejos",
    "Choose your name before adding a wishlist item.": (
        "Escolha seu nome antes de adicionar um item."
    ),
    "Enter a wishlist item before submitting.": (
        "Digite um item antes de enviar."
    ),
    "Wishlist item added.": "Item adicionado à lista de desejos.",
    "Family wishlists": "Listas de desejos da família",
    "No wishlist items have been added yet.": (
        "Ainda não foram adicionados itens às listas de desejos."
    ),
    "Organizer controls": "Controles do organizador",
    "Reset the Secret Santa draw": "Reiniciar o sorteio do Amigo Secreto",
    "Organizer password": "Senha do organizador",
    "Start a new draw": "Iniciar um novo sorteio",
    "Incorrect organizer password.": "Senha do organizador incorreta.",
    "A new Secret Santa draw is ready.": (
        "Um novo sorteio do Amigo Secreto está pronto."
    ),
    "Set an `ORGANIZER_PASSWORD` Streamlit secret to enable the reset button.": (
        "Defina o segredo `ORGANIZER_PASSWORD` no Streamlit para habilitar o botão de reinício."
    ),
    "For local use, delete `assignments.json` to start a new draw.": (
        "Para uso local, exclua `assignments.json` para iniciar um novo sorteio."
    ),
    "{name} has already received a Secret Santa.": (
        "{name} já recebeu um Amigo Secreto."
    ),
    "That pairing violates the Secret Santa rules or is already taken.": (
        "Essa combinação viola as regras do Amigo Secreto ou já foi escolhida."
    ),
    "That pairing leaves no valid assignments for the remaining family members.": (
        "Essa combinação não deixa sorteios válidos para os outros membros da família."
    ),
    "Someone else updated the Secret Santa list. Please try again.": (
        "Outra pessoa atualizou a lista do Amigo Secreto. Tente novamente."
    ),
    "Could not reach the private Secret Santa data repository.": (
        "Não foi possível acessar o repositório privado de dados do Amigo Secreto."
    ),
}

st.set_page_config(page_title="Secret Santa", page_icon="🎁", layout="centered")
language = st.selectbox("Language / Idioma", ("English", "Português"), key="language")


def t(text: str, **values: str) -> str:
    """Return translated interface text for the selected language."""
    translation = PORTUGUESE.get(text, text) if language == "Português" else text
    return translation.format(**values)


def reset_draw() -> None:
    """Start a new draw after organizer confirmation."""

    def replace_state(state: dict[str, object]) -> None:
        state.clear()
        state.update(new_state())

    update_state(replace_state)
    st.success(t("A new Secret Santa draw is ready."))


st.title("🎁 Secret Santa")
st.caption(t("Gift budget: please keep gifts at **$65 or less**."))

try:
    state = load_state()
except StateStorageError as error:
    st.error(t(str(error)))
    st.stop()

revealed = set(state["revealed"])
available = [name for name in PARTICIPANTS if name not in revealed]
wishlists = state["wishlists"]

draw_tab, wishlist_tab = st.tabs([t("Draw a name"), t("Add Wishlist")])

with draw_tab:
    st.write(t("Choose your name, then tell us whether you already drew a name."))
    if available:
        selected_name = st.selectbox(
            t("Your name"),
            available,
            index=None,
            placeholder=t("Choose your name"),
        )
        already_drew = st.radio(
            t("Did you already draw a name?"),
            (t("No"), t("Yes")),
            horizontal=True,
            disabled=selected_name is None,
        )

        if already_drew == t("Yes"):
            entered_recipient = st.text_input(
                t("Who did you draw?"),
                placeholder=t("Type their first name"),
                disabled=selected_name is None,
            )
            record_draw = st.button(
                t("Record my existing draw"),
                type="primary",
                disabled=selected_name is None or not entered_recipient.strip(),
            )
            if record_draw and selected_name:
                names_by_casefold = {name.casefold(): name for name in PARTICIPANTS}
                recipient = names_by_casefold.get(entered_recipient.strip().casefold())
                if recipient is None:
                    st.error(t("Please enter one of the family members' names."))
                else:
                    try:
                        update_state(
                            lambda latest: record_existing_draw(
                                latest, selected_name, recipient
                            )
                        )
                    except (StateStorageError, ValueError) as error:
                        st.error(t(str(error)))
                    else:
                        st.success(
                            t(
                                "Your existing draw was recorded. You are no longer in the draw bank."
                            )
                        )
        else:
            reveal = st.button(
                t("Reveal my Secret Santa"),
                type="primary",
                disabled=selected_name is None,
            )
            if reveal and selected_name:
                recipient_box: dict[str, str] = {}

                def lock_and_reveal(latest: dict[str, object]) -> None:
                    recipient_box["name"] = reveal_draw(latest, selected_name)

                try:
                    update_state(lock_and_reveal)
                except (StateStorageError, ValueError) as error:
                    st.error(t(str(error)))
                else:
                    recipient = recipient_box["name"]
                    st.balloons()
                    st.success(
                        t("Your Secret Santa is: **{recipient}**", recipient=recipient)
                    )
                    st.info(
                        t(
                            "Please keep this secret and close this page when you are done."
                        )
                    )

                    recipient_wishlist = wishlists.get(recipient, [])
                    if recipient_wishlist:
                        st.subheader(t("{name}'s wishlist", name=recipient))
                        for item in recipient_wishlist:
                            st.write(f"- {item}")
                    else:
                        st.caption(
                            t("{name} has not added a wishlist yet.", name=recipient)
                        )
    else:
        st.success(t("Everyone has received their Secret Santa!"))

with wishlist_tab:
    st.write(
        t(
            "Add as many gift ideas as you like. Please keep each idea at **$65 or less**."
        )
    )
    wishlist_name = st.selectbox(
        t("Your name"),
        PARTICIPANTS,
        index=None,
        placeholder=t("Choose your name"),
        key="wishlist_name",
    )
    item_description = st.text_area(
        t("Item description"),
        placeholder=t("Example: Cozy blanket, blue, available at Target"),
        max_chars=300,
    )
    if st.button(t("Add item to wishlist")):
        if wishlist_name is None:
            st.error(t("Choose your name before adding a wishlist item."))
        elif not item_description.strip():
            st.error(t("Enter a wishlist item before submitting."))
        else:

            def add_wishlist_item(latest: dict[str, object]) -> None:
                latest_wishlists = latest["wishlists"]
                assert isinstance(latest_wishlists, dict)
                latest_wishlists.setdefault(wishlist_name, []).append(
                    item_description.strip()
                )

            try:
                updated_state = update_state(add_wishlist_item)
            except StateStorageError as error:
                st.error(t(str(error)))
            else:
                wishlists = updated_state["wishlists"]
                st.success(t("Wishlist item added."))

    st.divider()
    st.subheader(t("Family wishlists"))
    if any(wishlists.values()):
        for name in PARTICIPANTS:
            items = wishlists.get(name, [])
            if items:
                st.markdown(f"**{name}**")
                for item in items:
                    st.write(f"- {item}")
    else:
        st.caption(t("No wishlist items have been added yet."))

with st.expander(t("Organizer controls")):
    organizer_password = os.environ.get("ORGANIZER_PASSWORD")
    if organizer_password:
        if st.checkbox(t("Reset the Secret Santa draw"), key="show_reset_controls"):
            entered_password = st.text_input(t("Organizer password"), type="password")
            if st.button(t("Start a new draw")):
                if hmac.compare_digest(entered_password, organizer_password):
                    try:
                        reset_draw()
                    except StateStorageError as error:
                        st.error(t(str(error)))
                else:
                    st.error(t("Incorrect organizer password."))
    else:
        st.caption(
            t(
                "Set an `ORGANIZER_PASSWORD` Streamlit secret to enable the reset button."
            )
        )
        if STATE_FILE.exists():
            st.caption(
                t("For local use, delete `assignments.json` to start a new draw.")
            )
