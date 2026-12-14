import asyncio
import sys
if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
from ipykernel.kernelapp import IPKernelApp
IPKernelApp.launch_instance()
