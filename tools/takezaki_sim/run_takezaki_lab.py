"""Run a Takezaki Lab session with isolated Gazebo and ROS processes."""
import argparse
import os
from pathlib import Path
import selectors
import signal
import socket
import subprocess
import sys
import tempfile
import time
import uuid

from ament_index_python.packages import get_package_share_directory
from gz.msgs.double_pb2 import Double
from gz.msgs.empty_pb2 import Empty
from gz.msgs.twist_pb2 import Twist
from gz.transport import Node


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('drive','drop'))
    parser.add_argument('--field-root',type=Path,required=True)
    parser.add_argument('--no-rviz',action='store_true')
    args=parser.parse_args()
    root=Path(__file__).resolve().parent
    out=args.field_root.resolve()/'gazebo-world/outputs/takezaki-manual-v12'
    world=out/('manual_drive_rviz.sdf' if args.mode=='drive' else 'crane_drop.sdf')
    env=dict(os.environ,GZ_PARTITION='takezaki_lab_'+uuid.uuid4().hex[:12],
             GZ_IP='127.0.0.1',LIBGL_ALWAYS_SOFTWARE='1',RMW_IMPLEMENTATION='rmw_zenoh_cpp')
    os.environ.update({k:env[k] for k in ('GZ_PARTITION','GZ_IP')})
    node=Node()
    twist=node.advertise('/cmd_vel',Twist)
    hoist=node.advertise('/contest/crane/height_command',Double)
    release=node.advertise('/contest/crane/release',Empty)
    children=[]

    def start(command, extra=None):
        children.append(subprocess.Popen(command,env=dict(env,**(extra or {})),start_new_session=True))

    def stop(_signal, _frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM,stop)
    with tempfile.TemporaryDirectory(prefix='takezaki-lab-') as tmp:
        try:
            with socket.socket() as sock:
                sock.bind(('127.0.0.1',0))
                port=sock.getsockname()[1]
            defaults=Path(get_package_share_directory('rmw_zenoh_cpp'))/'config'
            for kind, endpoint in [('session','tcp/localhost:7447'),('router','tcp/[::]:7447')]:
                path=Path(tmp)/f'{kind}.json5'
                path.write_text((defaults/f'DEFAULT_RMW_ZENOH_{kind.upper()}_CONFIG.json5').read_text()
                                .replace(endpoint,f'tcp/127.0.0.1:{port}'))
                env[f'ZENOH_{kind.upper()}_CONFIG_URI']=str(path)
            start(['gz','sim','-s','-r','--headless-rendering',str(world)],{'EGL_PLATFORM':'surfaceless'})
            start(['gz','sim','-g','--gui-config',str(out/'manual.gui.config')],{'QT_QPA_PLATFORM':'xcb'})
            if not args.no_rviz:
                start(['ros2','run','rmw_zenoh_cpp','rmw_zenohd'])
                time.sleep(2)
                start(['ros2','launch',str(root/'takezaki_cameras.launch.py')])
            print('竹崎フィールドを起動しました。描画と画像トピックの準備を待ってください。',flush=True)
            selector=selectors.DefaultSelector()
            selector.register(sys.stdin,selectors.EVENT_READ)
            commands={'w':(.8,0),'s':(-.4,0),'a':(.25,1.1),'d':(.25,-1.1),'stop':(0,0)}
            move=(0,0)
            pending=b''
            while all(p.poll() is None for p in children[:2]):
                if selector.select(.10):
                    data=os.read(sys.stdin.fileno(),4096)
                    if not data:
                        break
                    *lines,pending=(pending+data).split(b'\n')
                    for line in lines:
                        command=line.decode().strip()
                        if command=='quit':
                            return
                        if args.mode=='drive':
                            move=commands.get(command,(0,0))
                        elif command=='raise':
                            hoist.publish(Double(data=29))
                        elif command=='release':
                            release.publish(Empty())
                if args.mode=='drive':
                    message=Twist()
                    message.linear.x,message.angular.z=move
                    twist.publish(message)
        except KeyboardInterrupt:
            pass
        finally:
            for child in reversed(children):
                if child.poll() is None:
                    os.killpg(child.pid,signal.SIGINT)
                    try:
                        child.wait(timeout=14 if child.args[:2]==['ros2','launch'] else 6)
                    except subprocess.TimeoutExpired:
                        os.killpg(child.pid,signal.SIGKILL)
                        child.wait()


if __name__=='__main__':
    main()
