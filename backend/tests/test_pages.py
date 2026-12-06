import pytest
from fastapi import HTTPException
from app.main import ids

def test_parse_page_ranges():
    assert ids("1,3-5",5)==[0,2,3,4]

def test_reject_out_of_bounds():
    with pytest.raises(HTTPException):
        ids("1,6",5)

def test_reject_duplicate_pages():
    with pytest.raises(HTTPException):
        ids("2,2",5)
