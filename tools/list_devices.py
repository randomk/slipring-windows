"""Print cameras and microphones Slipring can use. Useful on a MacBook or Windows 11."""
import sys

print("Cameras")
try:
    import cv2
    if sys.platform == "darwin":
        from slipring.camera_darwin import CameraDenied, authorize_camera
        try:
            authorize_camera("0")
        except CameraDenied as e:
            raise SystemExit(str(e)) from e
    if sys.platform == "darwin":
        backends = (cv2.CAP_AVFOUNDATION,)
    elif sys.platform == "win32":
        backends = tuple(b for b in (getattr(cv2, "CAP_MSMF", None), getattr(cv2, "CAP_DSHOW", None),
                                     getattr(cv2, "CAP_ANY", 0)) if b is not None)
    else:
        backends = (cv2.CAP_V4L2,)
    found = False
    for index in range(6):
        opened = False
        for backend in backends:
            cap = cv2.VideoCapture(index, backend)
            opened = cap.isOpened()
            cap.release()
            if opened:
                break
        if opened:
            found = True
            print(f"  {index}")
    if not found:
        if sys.platform == "darwin":
            print("  none opened. On a Mac, grant Camera access and close other camera apps.")
        elif sys.platform == "win32":
            print("  none opened. On Windows, allow Camera for desktop apps and close other camera apps.")
        else:
            print("  none opened.")
except Exception as e:
    print(f"  could not list cameras: {e}")

print("Sound devices")
try:
    import sounddevice as sd
    for index, device in enumerate(sd.query_devices()):
        roles = []
        if device["max_input_channels"]:
            roles.append("in")
        if device["max_output_channels"]:
            roles.append("out")
        print(f"  {index}: {device['name']} ({', '.join(roles) or 'none'})")
except Exception as e:
    print(f"  could not list sound devices: {e}")
