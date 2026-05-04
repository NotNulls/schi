import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'postgresql://localhost/schi'
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # German speaking countries
    COUNTRIES = ['Deutschland', 'Österreich', 'Schweiz']

    # Ski levels (German)
    SKI_LEVELS = [
        'Anfänger',
        'Leicht Fortgeschritten',
        'Fortgeschritten',
        'Experte',
        'Profi'
    ]

    # Languages
    LANGUAGES = ['Deutsch', 'Englisch', 'Französisch', 'Italienisch']