# EDIAAS developer survey dashboard

A five-tab Streamlit application backed by PostgreSQL and 234,715 responses from the 2023–2026 Stack Overflow Developer Surveys. The app initializes the database on its first session. Its survey records are bundled with the app. Synthetic transaction-lab writes are temporary and reset when the host restarts.

## Publish on Streamlit Community Cloud

Upload the contents of this folder to the root of a GitHub repository, preserving the data directory. In Streamlit Community Cloud choose Create app, select the repository and branch, and enter `streamlit_app.py` as the main file. Choose a public app and share the resulting streamlit.app URL. Use a current Python release supported by the dependencies (the local verification used Python 3.14). The host installs the system packages listed in packages.txt. Allow the initial database load to finish before testing the charts. The database listens on a private Unix socket.

Survey data: Stack Exchange Inc., https://survey.stackoverflow.co/ . Database licensed under ODbL 1.0, contents under DbCL 1.0.
