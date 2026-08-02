import sys
import platform

def play_sound(sound_type: str = "success"):
    """
    Play subtle sci-fi terminal sound alerts on supported operating systems.
    """
    try:
        if platform.system() == "Windows":
            import winsound
            if sound_type == "success":
                # High pitch dual-chime for success
                winsound.Beep(880, 100)
                winsound.Beep(1760, 150)
            elif sound_type == "tool":
                # Quick click beep
                winsound.Beep(1200, 50)
            elif sound_type == "warning":
                # Low warning pitch
                winsound.Beep(440, 200)
            elif sound_type == "meta":
                # Futuristic synth triple chime
                winsound.Beep(523, 80)
                winsound.Beep(659, 80)
                winsound.Beep(784, 120)
        else:
            # Fallback bell sound on POSIX terminals
            sys.stdout.write('\a')
            sys.stdout.flush()
    except Exception:
        pass
