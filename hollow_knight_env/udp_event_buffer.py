import json
import socket
import threading

class UdpEventBuffer(threading.Thread):

    def __init__(self, host, port):
        """初始化操作"""
        super().__init__(daemon=True)
        self.host = host
        self.port = int(port)
        self._sock  = None
        self._stop  = threading.Event()
        self._lock  = threading.Lock()
        self._queue = []

    def run(self):
        """创建进程监听"""
        #                 使用IPV4         使用UDP
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        #            不是TCP/UDP协议层级  允许地址复用
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        #       绑定ip地址  绑定端口
        s.bind((self.host, self.port))
        self._sock = s
        # 阻塞接受最多等待0.25秒就抛出timeout异常
        s.settimeout(0.25)
        # 接收到结束信号才退出循环, 其中结束信号由stop函数设置
        while not self._stop.is_set():
            try:
                # 阻塞线程, 释放GIL锁
                data, _ = s.recvfrom(65535)
            except socket.timeout:
                # 若超时, 则继续
                continue
            except OSError:
                # 系统错误
                break
            try:
                # 使用json转化报文为utf-8格式
                obj = json.loads(data.decode("utf-8", errors="replace"))
                # 判断报文是否为dict格式
                if not isinstance(obj, dict):
                    continue
            except Exception:
                continue
            # 若锁被占用, 则会进入等待状态
            with self._lock:
                # 尝试拿到锁并往变量_queue中塞入报文
                self._queue.append(obj)

        try:
            s.close()
        except Exception:
            pass
        self._sock = None

    def stop(self):
        self._stop.set()

    def drain_events(self):
        # 若锁被占用, 则会进入等待状态
        with self._lock:
            # 尝试拿到锁并清空_queue
            evs = self._queue
            self._queue = []
        return evs
