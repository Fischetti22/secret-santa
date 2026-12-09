# Secret Santa

A Streamlit Secret Santa draw for the family. Each person chooses their name once and receives one unique recipient, can record a name they already drew, and can add gift ideas to their wishlist.

Pedro, Sydney, Selena, and Amelia cannot be matched with themselves or one another. The app also prevents every other self-match and duplicate recipient. Gifts should cost $65 or less.

## Run locally

```zsh
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Without GitHub secrets, the app stores the current draw in `assignments.json`. It is excluded from Git so nobody's assigned recipient is published. Delete that file to begin a new draw locally.

## Record an existing draw

After choosing their name, a participant can select **Yes** for “Did you already draw a name?” and enter the recipient they drew. The app records the pair, removes that participant from the available draw bank, and creates valid assignments around every recorded pairing.

Recorded pairings follow the same rules as new drawings: no one can draw themselves, Pedro/Sydney/Selena/Amelia cannot draw one another, and every recipient can be assigned only once.

## Deploy with Streamlit Community Cloud

1. Push this project to GitHub.
2. In [Streamlit Community Cloud](https://share.streamlit.io/), create an app from the repository.
3. Use `app.py` as the entry point.
4. Create a private repository for the state, such as `Fischetti22/secret-santa-data`, containing a `state.json` file.
5. Create a fine-grained GitHub personal access token limited to that repository with **Contents: Read and write** permission.
6. In the app's **Settings → Secrets**, add:

```toml
GITHUB_TOKEN = "your-fine-grained-token"
GITHUB_REPOSITORY = "Fischetti22/secret-santa-data"
ORGANIZER_PASSWORD = "your-organizer-password"
```

Do not commit the GitHub token or organizer password. With both GitHub secrets configured, the app stores assignments, recorded draws, and wishlists in the private repository, so Streamlit restarts and redeploys do not remove them.
