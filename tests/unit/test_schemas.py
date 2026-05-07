import pytest
from pydantic import ValidationError
from uuid import uuid4

from app.schemas.base import UserBase, PasswordMixin, UserCreate as BaseUserCreate, UserLogin as BaseUserLogin
from app.schemas.calculation import CalculationBase, CalculationUpdate
from app.schemas.user import PasswordUpdate, UserCreate


def test_user_create_password_length_check_direct():
    instance = UserCreate.model_construct(
        first_name="John",
        last_name="Doe",
        email="john@example.com",
        username="johndoe",
        password="Ab1!",
        confirm_password="Ab1!",
    )
    with pytest.raises(ValueError, match="at least 8 characters"):
        instance.validate_password_strength()


def test_password_update_valid():
    pu = PasswordUpdate(
        current_password="OldPass123!",
        new_password="NewPass456@",
        confirm_new_password="NewPass456@",
    )
    assert pu.new_password == "NewPass456@"
    assert pu.confirm_new_password == "NewPass456@"


def test_password_update_new_confirm_mismatch():
    with pytest.raises(ValidationError, match="do not match"):
        PasswordUpdate(
            current_password="OldPass123!",
            new_password="NewPass456@",
            confirm_new_password="DifferentPass789#",
        )


def test_password_update_new_same_as_current():
    with pytest.raises(ValidationError, match="different from current"):
        PasswordUpdate(
            current_password="SamePass123!",
            new_password="SamePass123!",
            confirm_new_password="SamePass123!",
        )


def test_calculation_base_rejects_single_input():
    with pytest.raises(ValidationError, match="at least 2"):
        CalculationBase(type="addition", inputs=[5.0])


def test_calculation_base_rejects_empty_inputs():
    with pytest.raises(ValidationError):
        CalculationBase(type="subtraction", inputs=[])


def test_calculation_base_accepts_two_inputs():
    cb = CalculationBase(type="addition", inputs=[1.0, 2.0])
    assert cb.inputs == [1.0, 2.0]


def test_calculation_update_rejects_single_input():
    with pytest.raises(ValidationError, match="at least 2"):
        CalculationUpdate(inputs=[5.0])


def test_calculation_update_accepts_two_inputs():
    cu = CalculationUpdate(inputs=[3.0, 7.0])
    assert cu.inputs == [3.0, 7.0]


def test_calculation_update_accepts_none_inputs():
    cu = CalculationUpdate(inputs=None)
    assert cu.inputs is None


def test_base_userbase_valid():
    u = UserBase(first_name="Jane", last_name="Doe", email="jane@example.com", username="janedoe")
    assert u.first_name == "Jane"
    assert u.username == "janedoe"


def test_base_password_mixin_valid():
    p = PasswordMixin(password="ValidPass1")
    assert p.password == "ValidPass1"


def test_base_password_mixin_no_uppercase():
    with pytest.raises(ValidationError, match="uppercase"):
        PasswordMixin(password="lowercase1")


def test_base_password_mixin_no_lowercase():
    with pytest.raises(ValidationError, match="lowercase"):
        PasswordMixin(password="UPPERCASE1")


def test_base_password_mixin_no_digit():
    with pytest.raises(ValidationError, match="digit"):
        PasswordMixin(password="NoDigitHere")


def test_base_usercreate_valid():
    uc = BaseUserCreate(
        first_name="John",
        last_name="Doe",
        email="john@example.com",
        username="johndoe",
        password="ValidPass1",
    )
    assert uc.username == "johndoe"


def test_base_userlogin_valid():
    ul = BaseUserLogin(username="johndoe", password="ValidPass1")
    assert ul.username == "johndoe"


STRONG = "SecurePass123!"

def _user_create(**overrides):
    data = dict(
        first_name="John",
        last_name="Doe",
        email=f"test_{uuid4().hex[:6]}@example.com",
        username=f"user_{uuid4().hex[:6]}",
        password=STRONG,
        confirm_password=STRONG,
    )
    data.update(overrides)
    return UserCreate(**data)


def test_user_create_valid():
    uc = _user_create()
    assert uc.first_name == "John"


def test_user_create_passwords_do_not_match():
    with pytest.raises(ValidationError, match="do not match"):
        _user_create(confirm_password="Different123!")


def test_user_create_no_uppercase():
    pw = "lowercase123!"
    with pytest.raises(ValidationError, match="uppercase"):
        _user_create(password=pw, confirm_password=pw)


def test_user_create_no_lowercase():
    pw = "UPPERCASE123!"
    with pytest.raises(ValidationError, match="lowercase"):
        _user_create(password=pw, confirm_password=pw)


def test_user_create_no_digit():
    pw = "NoDigitPass!"
    with pytest.raises(ValidationError, match="digit"):
        _user_create(password=pw, confirm_password=pw)


def test_user_create_no_special_character():
    pw = "NoSpecial123"
    with pytest.raises(ValidationError, match="special character"):
        _user_create(password=pw, confirm_password=pw)


def test_calculation_base_invalid_type_raises():
    with pytest.raises(ValidationError, match="one of"):
        CalculationBase(type="square_root", inputs=[1.0, 2.0])


def test_calculation_base_inputs_not_list_raises():
    with pytest.raises(ValidationError, match="valid list"):
        CalculationBase(type="addition", inputs="not-a-list")


def test_calculation_base_division_by_zero_raises():
    with pytest.raises(ValidationError, match="zero"):
        CalculationBase(type="division", inputs=[10.0, 0.0])
