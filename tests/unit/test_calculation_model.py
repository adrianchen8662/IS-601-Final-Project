import uuid
import pytest
from app.models.calculation import Addition, Calculation, Division, Multiplication, Subtraction


def _uid():
    return uuid.uuid4()


def test_base_calculation_get_result_raises_not_implemented():
    calc = Calculation(user_id=_uid(), inputs=[1, 2])
    with pytest.raises(NotImplementedError):
        calc.get_result()


def test_calculation_repr_contains_type_and_inputs():
    calc = Addition(user_id=_uid(), inputs=[3, 4])
    result = repr(calc)
    assert "addition" in result
    assert "[3, 4]" in result


def test_subtraction_repr():
    calc = Subtraction(user_id=_uid(), inputs=[10, 5])
    result = repr(calc)
    assert "subtraction" in result


def test_addition_get_result_raises_for_single_input():
    calc = Addition(user_id=_uid(), inputs=[5])
    with pytest.raises(ValueError, match="at least two numbers"):
        calc.get_result()


def test_subtraction_get_result_raises_for_non_list_inputs():
    calc = Subtraction(user_id=_uid(), inputs=[10, 3])
    calc.inputs = "not a list"
    with pytest.raises(ValueError, match="list"):
        calc.get_result()


def test_multiplication_get_result_raises_for_non_list_inputs():
    calc = Multiplication(user_id=_uid(), inputs=[2, 3])
    calc.inputs = 42
    with pytest.raises(ValueError, match="list"):
        calc.get_result()


def test_multiplication_get_result_raises_for_single_input():
    calc = Multiplication(user_id=_uid(), inputs=[7])
    with pytest.raises(ValueError, match="at least two numbers"):
        calc.get_result()


def test_division_get_result_raises_for_non_list_inputs():
    calc = Division(user_id=_uid(), inputs=[100, 2])
    calc.inputs = {"a": 1}
    with pytest.raises(ValueError, match="list"):
        calc.get_result()


def test_addition_get_result_raises_for_non_list_inputs():
    calc = Addition(user_id=_uid(), inputs=[1, 2])
    calc.inputs = "not-a-list"
    with pytest.raises(ValueError, match="list"):
        calc.get_result()


def test_addition_get_result_valid():
    calc = Addition(user_id=_uid(), inputs=[3, 4, 5])
    assert calc.get_result() == 12


def test_subtraction_get_result_raises_for_single_input():
    calc = Subtraction(user_id=_uid(), inputs=[5])
    with pytest.raises(ValueError, match="at least two numbers"):
        calc.get_result()


def test_subtraction_get_result_valid():
    calc = Subtraction(user_id=_uid(), inputs=[10, 3, 2])
    assert calc.get_result() == 5


def test_multiplication_get_result_valid():
    calc = Multiplication(user_id=_uid(), inputs=[2, 3, 4])
    assert calc.get_result() == 24


def test_division_get_result_valid():
    calc = Division(user_id=_uid(), inputs=[100, 2, 5])
    assert calc.get_result() == 10.0


def test_division_by_zero_raises():
    calc = Division(user_id=_uid(), inputs=[10, 0])
    with pytest.raises(ValueError, match="zero"):
        calc.get_result()


def test_division_get_result_raises_for_single_input():
    calc = Division(user_id=_uid(), inputs=[10])
    with pytest.raises(ValueError, match="at least two numbers"):
        calc.get_result()


def test_factory_addition():
    calc = Calculation.create("addition", _uid(), [1, 2])
    assert isinstance(calc, Addition)
    assert calc.get_result() == 3


def test_factory_subtraction():
    calc = Calculation.create("subtraction", _uid(), [10, 4])
    assert isinstance(calc, Subtraction)
    assert calc.get_result() == 6


def test_factory_multiplication():
    calc = Calculation.create("multiplication", _uid(), [3, 4])
    assert isinstance(calc, Multiplication)
    assert calc.get_result() == 12


def test_factory_division():
    calc = Calculation.create("division", _uid(), [20, 4])
    assert isinstance(calc, Division)
    assert calc.get_result() == 5.0


def test_factory_invalid_type_raises():
    with pytest.raises(ValueError, match="Unsupported"):
        Calculation.create("invalid_type", _uid(), [10, 3])
