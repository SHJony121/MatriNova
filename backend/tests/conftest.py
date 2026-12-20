import os

# These tests run the anemia service on its own, without the platform service that holds accounts.
os.environ["ANEMIA_AUTH_VERIFY_URL"] = "off"
