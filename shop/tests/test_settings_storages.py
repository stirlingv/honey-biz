"""Storage settings must use Django's STORAGES setting.

Django 5.1 removed the old STATICFILES_STORAGE / DEFAULT_FILE_STORAGE
settings, so setting them does nothing: WhiteNoise's compressed, hashed static
files and S3 media storage were silently switched off. These tests load the
settings module fresh with production-like environment variables and check
what STORAGES ends up as.
"""

import importlib.util
import sys
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase

SETTINGS_PATH = Path(__file__).resolve().parents[2] / 'bearcreek' / 'settings.py'


def load_settings(env, argv=('manage.py', 'runserver')):
    spec = importlib.util.spec_from_file_location('settings_under_test', SETTINGS_PATH)
    module = importlib.util.module_from_spec(spec)
    with mock.patch.dict('os.environ', env, clear=False), \
            mock.patch.object(sys, 'argv', list(argv)), \
            mock.patch('dotenv.load_dotenv'):
        spec.loader.exec_module(module)
    return module


class StoragesSettingTests(SimpleTestCase):
    def test_legacy_storage_settings_are_gone(self):
        module = load_settings({'USE_S3': 'False'})
        self.assertFalse(hasattr(module, 'STATICFILES_STORAGE'))
        self.assertFalse(hasattr(module, 'DEFAULT_FILE_STORAGE'))

    def test_production_static_files_use_whitenoise_manifest(self):
        module = load_settings({'USE_S3': 'False'})
        self.assertEqual(
            module.STORAGES['staticfiles']['BACKEND'],
            'whitenoise.storage.CompressedManifestStaticFilesStorage',
        )

    def test_test_runs_use_plain_static_storage(self):
        module = load_settings({'USE_S3': 'False'}, argv=('manage.py', 'test'))
        self.assertEqual(
            module.STORAGES['staticfiles']['BACKEND'],
            'django.contrib.staticfiles.storage.StaticFilesStorage',
        )

    def test_s3_media_when_enabled_with_bucket(self):
        module = load_settings({'USE_S3': 'True', 'AWS_STORAGE_BUCKET_NAME': 'honey-bucket'})
        self.assertEqual(
            module.STORAGES['default']['BACKEND'], 'storages.backends.s3boto3.S3Boto3Storage'
        )
        self.assertEqual(module.MEDIA_URL, 'https://honey-bucket.s3.amazonaws.com/')

    def test_s3_without_bucket_falls_back_to_local_storage(self):
        module = load_settings({'USE_S3': 'True', 'AWS_STORAGE_BUCKET_NAME': ''})
        self.assertEqual(
            module.STORAGES['default']['BACKEND'], 'django.core.files.storage.FileSystemStorage'
        )
        self.assertNotIn('None', module.MEDIA_URL)

    def test_local_media_by_default(self):
        module = load_settings({'USE_S3': 'False'})
        self.assertEqual(
            module.STORAGES['default']['BACKEND'], 'django.core.files.storage.FileSystemStorage'
        )
