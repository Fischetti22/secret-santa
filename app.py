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

st.set_page_config(page_title="Secret Santa", page_icon="🎁", layout="centered")


def reset_draw() -> None:
    """Start a new draw after organizer confirmation."""

    def replace_state(state: dict[str, object]) -> None:
        state.clear()
        state.update(new_state())

    update_state(replace_state)
    st.success("A new Secret Santa draw is ready.")


st.title("🎁 Secret Santa")
st.caption("Gift budget: please keep gifts at **$65 or less**.")

try:
    state = load_state()
except StateStorageError as error:
    st.error(str(error))
    st.stop()

assignments = state["assignments"]
revealed = set(state["revealed"])
available = [name for name in PARTICIPANTS if name not in revealed]
wishlists = state["wishlists"]

draw_tab, wishlist_tab = st.tabs(["Draw a name", "Add Wishlist"])

with draw_tab:
    st.write("Choose your name, then tell us whether you already drew a name.")
    if available:
        selected_name = st.selectbox(
            "Your name", available, index=None, placeholder="Choose your name"
        )
        already_drew = st.radio(
            "Did you already draw a name?",
            ("No", "Yes"),
            horizontal=True,
            disabled=selected_name is None,
        )

        if already_drew == "Yes":
            entered_recipient = st.text_input(
                "Who did you draw?",
                placeholder="Type their first name",
                disabled=selected_name is None,
            )
            record_draw = st.button(
                "Record my existing draw",
                type="primary",
                disabled=selected_name is None or not entered_recipient.strip(),
            )
            if record_draw and selected_name:
                names_by_casefold = {name.casefold(): name for name in PARTICIPANTS}
                recipient = names_by_casefold.get(entered_recipient.strip().casefold())
                if recipient is None:
                    st.error("Please enter one of the family members' names.")
                else:
                    try:
                        update_state(
                            lambda latest: record_existing_draw(
                                latest, selected_name, recipient
                            )
                        )
                    except (StateStorageError, ValueError) as error:
                        st.error(str(error))
                    else:
                        st.success(
                            "Your existing draw was recorded. You are no longer in the draw bank."
                        )
        else:
            reveal = st.button(
                "Reveal my Secret Santa", type="primary", disabled=selected_name is None
            )
            if reveal and selected_name:
                recipient_box: dict[str, str] = {}

                def lock_and_reveal(latest: dict[str, object]) -> None:
                    recipient_box["name"] = reveal_draw(latest, selected_name)

                try:
                    update_state(lock_and_reveal)
                except (StateStorageError, ValueError) as error:
                    st.error(str(error))
                else:
                    recipient = recipient_box["name"]
                    st.balloons()
                    st.success(f"Your Secret Santa is: **{recipient}**")
                    st.info("Please keep this secret and close this page when you are done.")

                    recipient_wishlist = wishlists.get(recipient, [])
                    if recipient_wishlist:
                        st.subheader(f"{recipient}'s wishlist")
                        for item in recipient_wishlist:
                            st.write(f"- {item}")
                    else:
                        st.caption(f"{recipient} has not added a wishlist yet.")
    else:
        st.success("Everyone has received their Secret Santa!")

with wishlist_tab:
    st.write("Add as many gift ideas as you like. Please keep each idea at **$65 or less**.")
    wishlist_name = st.selectbox(
        "Your name",
        PARTICIPANTS,
        index=None,
        placeholder="Choose your name",
        key="wishlist_name",
    )
    item_description = st.text_area(
        "Item description",
        placeholder="Example: Cozy blanket, blue, available at Target",
        max_chars=300,
    )
    if st.button("Add item to wishlist"):
        if wishlist_name is None:
            st.error("Choose your name before adding a wishlist item.")
        elif not item_description.strip():
            st.error("Enter a wishlist item before submitting.")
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
                st.error(str(error))
            else:
                wishlists = updated_state["wishlists"]
                st.success("Wishlist item added.")

    st.divider()
    st.subheader("Family wishlists")
    if any(wishlists.values()):
        for name in PARTICIPANTS:
            items = wishlists.get(name, [])
            if items:
                st.markdown(f"**{name}**")
                for item in items:
                    st.write(f"- {item}")
    else:
        st.caption("No wishlist items have been added yet.")

with st.expander("Organizer controls"):
    organizer_password = os.environ.get("ORGANIZER_PASSWORD")
    if organizer_password:
        if st.checkbox("Reset the Secret Santa draw", key="show_reset_controls"):
            entered_password = st.text_input("Organizer password", type="password")
            if st.button("Start a new draw"):
                if hmac.compare_digest(entered_password, organizer_password):
                    try:
                        reset_draw()
                    except StateStorageError as error:
                        st.error(str(error))
                else:
                    st.error("Incorrect organizer password.")
    else:
        st.caption(
            "Set an `ORGANIZER_PASSWORD` Streamlit secret to enable the reset button."
        )
        if STATE_FILE.exists():
            st.caption("For local use, delete `assignments.json` to start a new draw.")
