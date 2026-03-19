from locust import HttpUser, task, between
import time
import base64
import random

class DeviceApiUser(HttpUser):
    wait_time = between(0.5, 2)  # 用户操作间隔时间
    
    @task
    def call_device_api(self):
        # 生成当前时间戳
        current_time = str(int(time.time() * 1000))
        
        # 解码并修改原始EcommerceHeader中的时间戳
        original_header = "bGFuPWlkJmFwcF9uYW1lPW9zZWxsLmlkJmRldmljZV90eXBlPTEmZGV2aWNlX2lkPTk4NjY1NDY4LTIxZGItM2RkMS1iYjA0LTM0MGI5ODFkNzI3YyZ2ZXJzaW9uX2NvZGU9MzAyNSZ0aW1lX3pvbmU9OCZvcz1hbmRyb2lkLTI4JmRldmljZV9jb2RlPU9QUE8tUENSVDAwJm5ldD13aWZpJnZlcnNpb25fbmFtZT00LjE2LjAuYjM2MDUmdGltZXN0YW1wPTE3NDgzMzYyMDc1NTQ="
        decoded = base64.b64decode(original_header).decode('utf-8')
        parts = decoded.split('&')
        
        # 更新timestamp部分
        updated_parts = [part if not part.startswith('timestamp=') else f'timestamp={current_time}' for part in parts]
        updated_header = base64.b64encode('&'.join(updated_parts).encode('utf-8')).decode('utf-8')
        
        headers = {
            "Accept-Language": "in",
            "EcommerceHeader": updated_header,
            "Content-Type": "application/json"
        }
        
        payload = {
            "_deviceTime_": current_time
        }
        
        with self.client.post(
            "/api/Public/GetIsplatDisclaimer", 
            json=payload,
            headers=headers,
            name="设备API调用",
            catch_response=True
        ) as response:
            if response.status_code != 200:
                response.failure(f"状态码错误: {response.status_code}")
            elif not response.json().get("success", True):
                response.failure(f"业务错误: {response.text}")


#locust -f getlsplat_disclaimer_test.py --host=https://service.sit.osell.com