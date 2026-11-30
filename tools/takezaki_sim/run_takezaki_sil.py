"""Run the existing INO SIL against the Takezaki crane and field."""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

import yaml


def run(ino, out, controller, headless, reference_only, field_root):
    scripts=Path(__file__).resolve().parent
    root=field_root/'gazebo-world'
    field=root/'outputs/takezaki-manual-v12'
    package=ino/'ros2_ws/src/ino_mission_sim'
    if not controller and not reference_only:
        raise ValueError('Select the actual INO host C++ adapter with --controller-source')
    if reference_only and controller:
        raise ValueError('Select a real adapter or the stop-only connection test')
    placement=json.loads((field/'placement.json').read_text())
    out.mkdir(parents=True,exist_ok=False)
    scene=ET.parse(field/'crane_drop.sdf')
    for visual in scene.findall('.//visual'):
        name=visual.get('name','')
        preview=field/f'camera_preview_{name}.obj'
        if name.startswith('turf_blades_') and preview.is_file():
            visual.find('geometry/mesh/uri').text=preview.as_uri()
    for sensor in scene.findall(".//sensor[@type='camera']"):
        sensor.find('update_rate').text='5'
    field_world=out/'takezaki_crane.sdf'
    scene.write(field_world,encoding='unicode')
    (out/'manual.gui.config').write_bytes((field/'manual.gui.config').read_bytes())
    origin=placement['cradle_enu_m']
    gx,gy=json.loads((root/'outputs/crane-route-v8/route.json').read_text())['goal_enu_m']
    (ox,oy)=origin
    source=json.loads((root/'outputs/contest-field-v2/source.json').read_text())
    coord=source['coordinate_system']
    lat=coord['origin_latitude_deg']+gy/110946.252
    lon=coord['origin_longitude_deg']+gx/(111320*math.cos(math.radians(lat)))
    configuration={
        'extends':str(package/'config/firmware/descent.yaml'),
        'release_height_m':30.,
        'duration_s':480.,
        'geofence_m':165.,
        'goal_xy_m':[gx-ox,gy-oy],
        'goal_lat_lon':[lat,lon],
        'stop_on_landing':False,
        'takezaki_field':{'world':str(field_world),
                          'terrain':str(field/'terrain_collision.obj'),
                          'height_sampler':str(scripts/'takezaki_terrain.py'),
                          'origin_xy_m':origin},
        'descent':{'wind':{'mean_enu_mps':[0.,0.,0.]},'parachute':{'trigger':'time','trigger_time_s':1.}},
    }
    if reference_only:
        configuration['stop_on_landing']=True
    config=out/'takezaki.yaml'
    config.write_text(yaml.safe_dump(configuration))
    command=[sys.executable,str(package/'tools/run_mission.py'),'--config',str(config),'--out',str(out)]
    for path in controller:
        command.extend(['--controller-source',str(path.resolve())])
    if headless:
        command.append('--headless')
    os.execvpe(command[0],command,dict(os.environ,LIBGL_ALWAYS_SOFTWARE='1',QT_QPA_PLATFORM='xcb',
                                      **({'EGL_PLATFORM':'surfaceless'} if headless else {})))


def crane(out, action):
    manifest=json.loads((out/'request-manifest.json').read_text())
    env=dict(os.environ,GZ_PARTITION=manifest['partition'],GZ_IP='127.0.0.1')
    if action=='raise':
        message=['/contest/crane/height_command','gz.msgs.Double','data: 29']
    else:
        status=json.loads((out/'status.json').read_text())
        if not 29.7<=status['altitude_m']<=30.3 or status['released']:
            raise ValueError('CanSat must be held between 29.7 and 30.3 m before release')
        message=['/contest/crane/release','gz.msgs.Empty','']
    topic, kind, payload=message
    subprocess.run(['gz','topic','-t',topic,'-m',kind,'-p',payload],env=env,check=True,timeout=10)
    if action=='release':
        (out/'field-release.request').touch()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    launch=sub.add_parser('run')
    launch.add_argument('--ino',type=Path,default=Path.home()/'CanSat-INO/INO')
    launch.add_argument('--controller-source',type=Path,action='append',default=[])
    launch.add_argument('--field-root',type=Path,required=True)
    launch.add_argument('--out',type=Path,required=True)
    launch.add_argument('--headless',action='store_true')
    launch.add_argument('--reference-only',action='store_true',help='Stop-only flight and contact check')
    for command in ('raise','release'):
        sub.add_parser(command).add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    if args.action=='run':
        raise SystemExit(run(args.ino.resolve(),args.out.resolve(),args.controller_source,args.headless,args.reference_only,args.field_root.resolve()))
    crane(args.out.resolve(),args.action)
