"""Databaselaag: connectie, migraties en queryfuncties.

Geen ORM. De schema's zijn klein en stabiel genoeg om met platte SQL te
onderhouden — zie db/migrations/ voor het schema en db/queries.py voor alle
lees- en schrijfoperaties die fetcher/ en web/ gebruiken.
"""
