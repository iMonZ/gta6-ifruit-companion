import unittest

try:
    import numpy as np
except ImportError:
    np = None
else:
    from clip_offset import match


@unittest.skipIf(np is None, "NumPy is optional")
class OffsetTest(unittest.TestCase):
    def test_delayed_original_and_extra_copy_picture(self):
        a = np.array([800, 840, 920]), np.array([[3.], [40.], [60.]])
        b = np.array([0, 40, 80, 120]), np.array([[3.], [40.], [47.], [59.]])
        self.assertEqual(match(a, b).tolist(), [800, 800, 800])

    def test_repeated_unrelated_and_distant_pictures(self):
        a = np.array([0, 40, 3000]), np.array([[3.], [40.], [60.]])
        b = np.array([0, 40, 80, 120]), np.array([[3.], [3.], [47.], [60.]])
        self.assertEqual(match(a, b).tolist(), [])
