from PIL import Image
import numpy as np
from capture import stitch,join_frames

def test_exact_stitch():
    a=Image.fromarray(np.random.default_rng(1).integers(0,256,(1200,180,3),dtype=np.uint8))
    frames=[a.crop((0,y,180,y+400)) for y in (0,200,400,600,800)]
    assert np.array_equal(np.asarray(stitch(frames)),np.asarray(a))
    assert join_frames(frames[0],frames[0])==0

def test_reject_gap():
    a=Image.fromarray(np.random.default_rng(1).integers(0,256,(400,180,3),dtype=np.uint8))
    b=Image.fromarray(np.random.default_rng(2).integers(0,256,(400,180,3),dtype=np.uint8))
    import pytest
    with pytest.raises(ValueError): join_frames(a,b)
