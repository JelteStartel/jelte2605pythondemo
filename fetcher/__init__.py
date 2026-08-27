"""GSC-fetcher: draait als Railway cron service, 's nachts.

Praat nooit met de webapp — schrijft alleen naar Postgres. Een trage of
gefaalde GSC-call mag de app nooit blokkeren, vandaar de scheiding.
"""
