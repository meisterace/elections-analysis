import os
import boto3
import threading
from datetime import datetime
from config.app_config import get_config
from botocore.exceptions import ClientError


class DoSpace:
    def __init__(self, config=get_config()):
        self.config = config

    def store_file(self, file, file_name):
        if self.config.STORAGE_BUCKET == 'local':
            home_dir = os.path.expanduser("~")
            bucket_dir = os.path.join(home_dir, "finder_bucket/images")
            os.makedirs(bucket_dir, exist_ok=True)
            file_path = f'{os.path.join(bucket_dir, file_name)}_{datetime.now().timestamp()}.jpg'
            file_path = file_path.replace("_", "_")

            with open(file_path, "wb") as out_file:
                out_file.write(file.read())

            return file_name, file_path

        else:
            bucket_session = boto3.session.Session()
            bucket_client = bucket_session.client(
                service_name='s3',
                region_name=self.config.BUCKET_REGION,
                aws_access_key_id=self.config.BUCKET_ACCESS_KEY_ID,
                aws_secret_access_key=self.config.BUCKET_ACCESS_KEY,
                endpoint_url=self.config.BUCKET_URL
            )

            file_name = f"{file_name.replace(' ', '_')}_{datetime.now().timestamp()}".replace('.', '_')
            file_path = f'images/{file_name}.jpg'

            file_content = file.read()

            def upload_file():
                try:
                    bucket_client.put_object(
                        Bucket=self.config.BUCKET_NAME,
                        Key=file_path,
                        Body=file_content,
                        ACL='public-read'
                    )
                except ClientError as e:
                    print("storing:", e)

            threading.Thread(target=upload_file).start()

            print('storage return')
            return file_name, f'https://{self.config.BUCKET_NAME}.{bucket_client.meta.region_name}.digitaloceanspaces.com/{file_path}'

