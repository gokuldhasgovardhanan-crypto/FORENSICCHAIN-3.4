from scripts.configure_pair import config
import pytest,base64
from urllib.parse import urlsplit,unquote

def test_pair():
    key=base64.b64encode(bytes(range(32))).decode()
    password='a:@?$/+%#='
    settings=dict(line.split('=',1) for line in config('aws-0-ap-south-1.pooler.supabase.com',password,key).splitlines())
    url=urlsplit(settings['FC2_DATABASE_URL'])
    assert unquote(url.password)==password and url.port==5432
    assert settings['FC2_VAULT_KEY']==key and settings['FC2_PUBLISHABLE_KEY'].startswith('sb_publishable_')
    with pytest.raises(ValueError):config('fake.example.com',password,key)
    with pytest.raises(ValueError):config(url.hostname,password,'abcd')
