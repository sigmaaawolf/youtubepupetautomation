"""
One-time helper to get your YOUTUBE_REFRESH_TOKEN.
Run once on a laptop/PC (not on GitHub Actions):
  pip install google-auth-oauthlib
  python get_refresh_token.py
Place your downloaded 'client_secret.json' from Google Cloud Console
in the same folder before running.
"""
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

def main():
    flow = InstalledAppFlow.from_client_secrets_file("client_secret.json", SCOPES)
    creds = flow.run_local_server(port=0)
    print("\n=== Copy these 3 values into GitHub Repository Secrets ===")
    print("YOUTUBE_CLIENT_ID     :", creds.client_id)
    print("YOUTUBE_CLIENT_SECRET :", creds.client_secret)
    print("YOUTUBE_REFRESH_TOKEN :", creds.refresh_token)

if __name__ == "__main__":
    main()
