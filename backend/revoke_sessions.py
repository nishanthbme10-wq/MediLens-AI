
from getpass import getpass

from app.core.supabase import get_supabase_client

supabase = get_supabase_client()

email = input("Registered email: ").strip().lower()
password = getpass("Current password: ")

try:
    supabase.auth.sign_in_with_password({
        "email": email,
        "password": password
    })

    # Default scope is global: revoke all sessions
    supabase.auth.sign_out()

    print("SUCCESS: All refresh-token sessions revoked.")

except Exception:
    print("FAILED: Sign-in or global sign-out failed.")
    print("Check credentials and try again.")

