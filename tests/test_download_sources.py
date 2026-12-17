import gzip
import hashlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from check_sources import matches, rows_sha256
from download_sources import INPI_FILENAME, fetch_inpi, fetch_sirene, load_env


class DownloadSourcesTests(unittest.TestCase):
    def test_gzip_content_is_checked_independently_of_header(self):
        content = b'siren,target_year\n123456789,2025\n'
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'source.csv.gz'
            with path.open('wb') as output:
                with gzip.GzipFile(fileobj=output, mode='wb', mtime=123) as archive:
                    archive.write(content)
            details = {'content_sha256': hashlib.sha256(content).hexdigest()}
            self.assertTrue(matches(path, details))
            self.assertFalse(matches(path, {'content_sha256': '0' * 64}))

    def test_bodacc_rows_can_arrive_in_another_order(self):
        with tempfile.TemporaryDirectory() as directory:
            original = Path(directory) / 'original.csv.gz'
            reordered = Path(directory) / 'reordered.csv.gz'
            with gzip.open(original, 'wt', encoding='utf-8', newline='') as output:
                output.write('id,value\n1,alpha\n2,beta\n')
            with gzip.open(reordered, 'wt', encoding='utf-8', newline='') as output:
                output.write('id,value\n2,beta\n1,alpha\n')
            with gzip.open(original, 'rb') as source:
                content_hash = hashlib.sha256(source.read()).hexdigest()
            details = {'content_sha256': content_hash, 'rows_sha256': rows_sha256(original)}
            self.assertTrue(matches(reordered, details))
            with gzip.open(reordered, 'wt', encoding='utf-8', newline='') as output:
                output.write('id,value\n2,changed\n1,alpha\n')
            self.assertFalse(matches(reordered, details))

    def test_sirene_download_verifies_before_rename(self):
        content = b'parquet test'
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'sirene.parquet'
            details = {'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest()}
            with patch('download_sources.urlopen', return_value=io.BytesIO(content)):
                fetch_sirene(target, details)
            self.assertEqual(target.read_bytes(), content)
            with patch('download_sources.urlopen', return_value=io.BytesIO(b'wrong')):
                with self.assertRaises(ValueError):
                    fetch_sirene(target, details)
            self.assertEqual(target.read_bytes(), content)

    def test_inpi_uses_ftp_credentials_from_arguments(self):
        content = b'inpi archive test'
        details = {'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest()}
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / INPI_FILENAME
            with patch('download_sources.FTP') as ftp_type:
                ftp = ftp_type.return_value.__enter__.return_value
                ftp.nlst.return_value = [INPI_FILENAME]
                ftp.retrbinary.side_effect = lambda _command, callback: callback(content)
                fetch_inpi(target, details, 'user@example.org', 'secret', 'inpi.example')
                ftp.connect.assert_called_once_with('inpi.example', 21)
                ftp.login.assert_called_once_with(user='user@example.org', passwd='secret')
                ftp.retrbinary.assert_called_once()
                self.assertEqual(ftp.retrbinary.call_args.args[0], 'RETR ' + INPI_FILENAME)
            self.assertEqual(target.read_bytes(), content)

    def test_env_file_reads_password_with_equals_sign(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / '.env'
            path.write_text('INPI_SFTP_USER=user\nINPI_SFTP_PASSWORD="a=b"\n')
            self.assertEqual(load_env(path)['INPI_SFTP_PASSWORD'], 'a=b')


if __name__ == '__main__':
    unittest.main()
