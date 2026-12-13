#!/usr/bin/env python3
"""YogaService v0.7 - Lenovo Yoga 300-11IBR / FydeOS."""
import os
import fcntl
import struct
import time
import math
import signal
import argparse
from pathlib import Path

KEY_DELAY = 0.03
ROTATION_DELAY = 0.35


def read_sensor(i):
    p = Path(f'/sys/bus/iio/devices/iio:device{i}')
    return tuple(int((p / f'in_accel_{a}_raw').read_text()) for a in 'xyz')


def normalize(v):
    n = math.sqrt(sum(a*a for a in v))
    if 95 < n < 155:
        return v
    if 190 < n < 310:
        return tuple(a/2 for a in v)
    return None


def hinge(lid, base):
    lid = normalize(lid)
    base = normalize(base)
    if lid is None or base is None:
        return None
    x, y, z = lid
    bx, by, bz = base
    if math.hypot(x,z) < 70 or math.hypot(by,bz) < 70:
        return None
    a = math.degrees(math.atan2(x,z))
    b = math.degrees(math.atan2(by,bz))
    return (a-b+180) % 360


def orientation(lid):
    lid = normalize(lid)
    if lid is None:
        return None, 'MOTION'
    x,y,z = lid
    if max(abs(x),abs(y)) < 85:
        return None, 'FLAT/TILT'
    if abs(abs(x)-abs(y)) < 20:
        return None, 'DIAGONAL'
    if abs(x) > abs(y):
        return (0 if x > 0 else 2), 'X'
    return (1 if y > 0 else 3), 'Y'


def lid_state():
    for p in Path('/proc/acpi/button/lid').glob('*/state'):
        try:
            return p.read_text().split()[-1].lower()
        except (OSError, IndexError):
            pass
    return 'unknown'


def create(name,typ,codes,product):
    fd = os.open('/dev/uinput',os.O_WRONLY | os.O_NONBLOCK)
    try:
        fcntl.ioctl(fd,0x40045564,typ)
        for code in codes:
            fcntl.ioctl(fd,0x40045565 if typ == 1 else 0x4004556d,code)
        setup = struct.pack('HHHH80sI',3 if typ == 1 else 0x19,0x1234,product,1,name.encode(),0)
        fcntl.ioctl(fd,0x405c5503,setup)
        fcntl.ioctl(fd,0x5501)
        return fd
    except BaseException:
        os.close(fd)
        raise


def event(fd,typ,code,value):
    os.write(fd,struct.pack('llHHi',0,0,typ,code,value))
    os.write(fd,struct.pack('llHHi',0,0,0,0,0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--debug',action='store_true',help='Print every sensor sample')
    args = parser.parse_args()
    stopping = False
    def request_stop(signum, frame):
        nonlocal stopping
        stopping = True
    signal.signal(signal.SIGTERM,request_stop)
    signal.signal(signal.SIGINT,request_stop)
    kb = sw = None
    mode = 'LAPTOP'
    current = 0
    mc = rc = None
    mn = rn = 0

    def rotate_to(target):
        nonlocal current
        for _ in range((target-current)%4):
            for key,value in [(29,1),(42,1),(173,1),(173,0),(42,0),(29,0)]:
                event(kb,1,key,value)
                time.sleep(KEY_DELAY)
            time.sleep(ROTATION_DELAY)
            current = (current+1)%4
            print('ROTATION SENT:',current*90,flush=True)

    # Prevent simultaneous copies of the daemon.
    lock = open('/run/yogaservice.lock','a')
    try:
        fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock.close()
        print('YogaService is already running.',flush=True)
        return 1
    try:
        kb = create('Yoga Rotation Keyboard',1,list(range(1,89))+[173],0x5678)
        sw = create('Yoga Tablet Switch',5,[1],0x5679)
        time.sleep(5)
        event(sw,5,1,0)
        print('YogaService v0.7 STARTED',flush=True)
        while not stopping:
            lid = read_sensor(0)
            base = read_sensor(1)
            angle = hinge(lid,base)
            state = lid_state()
            desired,reason = orientation(lid)
            target = None
            if state == 'closed':
                target = 'LAPTOP'
            elif angle is not None:
                if state == 'open' and 200 < angle < 360:
                    target = 'TABLET'
                elif 20 < angle < 160:
                    target = 'LAPTOP'
            if target is None:
                mc = None
                mn = 0
            elif target == mc:
                mn += 1
            else:
                mc = target
                mn = 1
            if mn >= 3 and target != mode:
                mode = target
                event(sw,5,1,int(mode == 'TABLET'))
                print('MODE CHANGED:',mode,flush=True)
                rc = None
                rn = 0
            if state == 'open' and mode == 'TABLET':
                if desired is None:
                    rc = None
                    rn = 0
                elif desired == rc:
                    rn += 1
                else:
                    rc = desired
                    rn = 1
                if rn >= 3 and desired != current:
                    rotate_to(desired)
                    rn = 0
            else:
                rc = None
                rn = 0
                if state == 'open' and current != 0:
                    rotate_to(0)
            if args.debug:
                a = '---' if angle is None else f'{angle:.1f}'
                r = 'HOLD' if desired is None else str(desired*90)
                print(f'HINGE:{a:>6} | MODE:{mode:>6} | XYZ:{lid} | TARGET:{r:>4} | REASON:{reason} | SCREEN:{current*90}',flush=True)
            time.sleep(0.3)
    finally:
        try:
            if sw is not None:
                event(sw,5,1,0)
            if kb is not None and lid_state() == 'open':
                rotate_to(0)
        finally:
            time.sleep(1)
            for fd in (kb,sw):
                if fd is not None:
                    try:
                        fcntl.ioctl(fd,0x5502)
                    except OSError:
                        pass
                    finally:
                        os.close(fd)
            lock.close()
            print('STOPPED. KEYBOARD ENABLED.',flush=True)
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
