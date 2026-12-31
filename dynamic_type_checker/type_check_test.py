from collections.abc import Callable
import functools
import inspect
from inspect import Parameter
import types
import typing
from typing import Any, Literal, overload

from frozendict import frozendict
from inline_snapshot import get_snapshot_value, snapshot
import pytest as pt
from utils import unreachable
from utils.test_utils import check_for_errors

from .errors import DynamicTypeCheckingError
from .errors.function_checking import (
    FunctionArgumentsTypeCheckingError,
    FunctionBindingError,
    FunctionDefaultArgumentsTypeCheckingError,
    FunctionReturnTypeCheckingError,
    FunctionTypeCheckingAuxiliaryError,
    FunctionTypeCheckingError,
    InvalidArgument,
    InvalidArguments,
    InvalidDefaultArgument,
    InvalidDefaultArguments,
    InvalidReturnValue,
    NoMatchingOverloadError,
    OverloadDefaultArgumentsTypeCheckingError,
    OverloadReturnTypeCheckingError,
    OverloadTypeCheckingAuxiliaryError,
    OverloadTypeCheckingError,
)
from .errors.malformed_type import NestedMalformedTypeError
from .errors.unknown import NestedUnknownTypeError
from .test_utils import (
    CallableClass,
    ScopedTypeVariables,
    binary_overloaded_function,
    double_bounded,
    format_error,
    fully_mixed_function,
    incorrect_default_argument_function,
    incorrect_default_arguments_function,
    invalid_return_type_function_with_args,
    keyword_arg_fn,
    misused_string_or_bytes,
    no_argument_function,
    no_constraints,
    none_bound,
    one_overload_function,
    overloaded_function_with_incorrect_default_argument,
    overloaded_function_with_multiple_incorrect_default_arguments,
    partially_typed_arguments_function,
    partially_typed_overloaded_function,
    positional_keyword_arg_fn,
    positional_only_arg_fn,
    replace_id,
    self_bounded,
    single_constraint,
    tuple_bound,
    type_error_function,
    unknown_argument_type_function,
    unknown_return_type_function,
    untyped_arguments_function,
    untyped_return_function,
    variadic_arg_function,
    variadic_kwarg_function,
    widening_overloaded_function,
    wrong_return_type_function,
)
from .type_check import type_check
from .utils import FunctionArguments
from .warnings import DisabledTypeCheckingWarning
from .wrapped_types.signature import Signature


@pt.mark.parametrize(
    "obj, error_msg",
    [
        # callable class
        (
            CallableClass(),
            snapshot(
                "Currently, only functions are supported by `type_check`, got `<dynamic_type_checker.test_utils.CallableClass object at [ID]>`."
            ),
        ),
        # arbitrary object
        (4, snapshot("Currently, only functions are supported by `type_check`, got `4`.")),
        # type
        (
            bool,
            snapshot(
                "Currently, only functions are supported by `type_check`, got `<class 'bool'>`."
            ),
        ),
        # property
        (
            property(positional_only_arg_fn),
            snapshot(
                "Currently, only functions are supported by `type_check`, got `<property object at [ID]>`."
            ),
        ),
    ],
)
def test_type_check_non_function(obj: Any, error_msg: str) -> None:
    with pt.raises(NotImplementedError) as e:
        type_check(obj)
    assert format_error(e.value) == error_msg


def validate_type_checked_function_call(call: Callable[[], Any], expected: Any) -> None:
    error = (
        FunctionTypeCheckingError
        if isinstance(expected, (FunctionTypeCheckingAuxiliaryError, FunctionTypeCheckingError))
        or (
            isinstance(expected, type)
            and issubclass(
                expected, (FunctionTypeCheckingAuxiliaryError, FunctionTypeCheckingError)
            )
        )
        else expected
    )
    with check_for_errors(error) as e:
        assert call() == expected
    if isinstance(expected, type):
        if issubclass(expected, FunctionTypeCheckingAuxiliaryError):
            if issubclass(expected, OverloadTypeCheckingAuxiliaryError):
                assert type(e.value) == OverloadTypeCheckingError
            else:
                assert type(e.value) == FunctionTypeCheckingError
            assert type(e.value.error) == expected
        elif issubclass(expected, Exception):
            assert type(e.value) == expected
    if isinstance(expected, FunctionTypeCheckingAuxiliaryError):
        if isinstance(expected, OverloadTypeCheckingAuxiliaryError):
            assert type(e.value) == OverloadTypeCheckingError
        else:
            assert type(e.value) == FunctionTypeCheckingError
        assert e.value.error == expected
    if isinstance(expected, FunctionTypeCheckingError):
        assert type(e.value) == type(expected)
        assert e.value == expected


@pt.mark.parametrize(
    "fn, inputs, expected",
    [
        (no_argument_function, ((), {}), None),
        (no_argument_function, (("positional_argument",), {}), FunctionBindingError),
        (no_argument_function, ((), dict(keyword="argument")), FunctionBindingError),
        (positional_only_arg_fn, ((3,), {}), 4),
        (positional_only_arg_fn, ((), {}), FunctionBindingError),
        (positional_only_arg_fn, ((1, 2), {}), FunctionBindingError),
        (positional_only_arg_fn, ((), dict(keyword=3)), FunctionBindingError),
        (
            positional_only_arg_fn,
            (("4",), {}),
            FunctionArgumentsTypeCheckingError(
                InvalidArguments(
                    [
                        InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                            Parameter("x", Parameter.POSITIONAL_ONLY, annotation=int), "4"
                        )
                    ]
                ),
                FunctionArguments(
                    "4"  # mypy: ignore[arg-type]
                ),
            ),
        ),
        (type_check(positional_only_arg_fn), (("4",), {}), FunctionArgumentsTypeCheckingError),
        # Double wrapping.
        (type_check(positional_only_arg_fn), ((3,), {}), 4),
        (positional_keyword_arg_fn, ((2, 3), {}), 8),
        (positional_keyword_arg_fn, ((2,), dict(y=3)), 8),
        (positional_keyword_arg_fn, ((), dict(y=2, x=3)), 9),
        (keyword_arg_fn, ((), dict(idx=-2, seq=(1.0, 2.0, 4.0))), 2),
        (keyword_arg_fn, ((), dict(idx=3, seq=(1.0, 2.0, 4.0))), IndexError),
        (
            keyword_arg_fn,
            ((), dict(idx="x", seq=(1, 2, 4))),
            FunctionArgumentsTypeCheckingError(
                InvalidArguments(
                    [
                        InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                            Parameter("idx", Parameter.KEYWORD_ONLY, annotation=int), "x"
                        )
                    ]
                ),
                FunctionArguments(
                    (),
                    dict(idx="x", seq=(1, 2, 4)),  # mypy: ignore[arg-type]
                ),
            ),
        ),
        (
            keyword_arg_fn,
            ((), dict(idx=3, seq=[1, 2])),
            FunctionArgumentsTypeCheckingError(
                InvalidArguments(
                    [
                        InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                            Parameter("seq", Parameter.KEYWORD_ONLY, annotation=tuple), [1, 2]
                        )
                    ]
                ),
                FunctionArguments(
                    (),
                    dict(idx=3, seq=[1, 2]),  # mypy: ignore[arg-type]
                ),
            ),
        ),
        (
            keyword_arg_fn,
            ((), dict(idx=0, seq=("string",))),
            FunctionTypeCheckingError._from_callable(
                keyword_arg_fn,
                FunctionReturnTypeCheckingError(
                    InvalidReturnValue._from_annotation(float, "string")
                ),
            ),
        ),
        (type_error_function, ((), {}), TypeError),
        pt.param(type_error_function, ((), {}), None, marks=pt.mark.xfail),
        (type_error_function, ((), dict(kw=None)), FunctionBindingError),
        (
            type_error_function,
            ((3.0,), dict()),
            FunctionArgumentsTypeCheckingError(
                InvalidArguments(
                    [
                        InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                            Parameter("args", Parameter.VAR_POSITIONAL, annotation=int), (3.0,)
                        )
                    ]
                ),
                FunctionArguments(
                    (3.0,)  # mypy: ignore[arg-type]
                ),
            ),
        ),
        (variadic_arg_function, ((), {}), ()),
        (variadic_arg_function, ((True,), {}), (True,)),
        (variadic_arg_function, ((True, False), {}), (True, False)),
        (
            variadic_arg_function,
            (("b", "a"), {}),
            FunctionTypeCheckingError._from_callable(
                variadic_arg_function,
                FunctionArgumentsTypeCheckingError(
                    InvalidArguments(
                        [
                            InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                                Parameter("args", Parameter.VAR_POSITIONAL, annotation=bool),
                                ("b", "a"),
                            )
                        ]
                    ),
                    FunctionArguments(
                        ("b", "a")  # mypy: ignore[arg-type]
                    ),
                ),
            ),
        ),
        (variadic_kwarg_function, ((), {}), {}),
        (variadic_kwarg_function, ((), dict(a="b")), dict(a="b")),
        (variadic_kwarg_function, ((), dict(a="b", b="c")), dict(b="c", a="b")),
        (variadic_kwarg_function, ((), {"invalid id": "oops"}), {"invalid id": "oops"}),
        (variadic_kwarg_function, ((3,), dict(a="b", b="c", c="d")), FunctionBindingError),
        (
            variadic_kwarg_function,
            ((), dict(a=5, b=10)),
            FunctionArgumentsTypeCheckingError(
                InvalidArguments(
                    [
                        InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                            Parameter("kwargs", Parameter.VAR_KEYWORD, annotation=str),
                            dict(a=5, b=10),
                        )
                    ]
                ),
                FunctionArguments(
                    (),
                    dict(a=5, b=10),  # mypy: ignore[arg-type]
                ),
            ),
        ),
        (
            fully_mixed_function,
            (("pos_one", "pos_two"), dict(keyword=4.0, mixed=3)),
            ("pos_one", "pos_two", 3, 4.0),
        ),
        (
            fully_mixed_function,
            (("pos_one", "pos_two", 3, False, True), dict(kwarg=(), keyword=6.0, kwarg2=((),))),
            ("pos_one", "pos_two", 3, False, True, 6.0, (), ((),)),
        ),
        (
            fully_mixed_function,
            (("pos_one", 3), dict(keyword=4.0, mixed=3)),
            FunctionArgumentsTypeCheckingError,
        ),
        (
            fully_mixed_function,
            ((1, 2), dict(keyword=4.0, mixed=3)),
            FunctionArgumentsTypeCheckingError(
                InvalidArguments(
                    [
                        InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                            Parameter("pos_one", Parameter.POSITIONAL_ONLY, annotation=str), 1
                        ),
                        InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                            Parameter("pos_two", Parameter.POSITIONAL_ONLY, annotation=str), 2
                        ),
                    ]
                ),
                FunctionArguments(
                    (1, 2),  # mypy: ignore[arg-type]
                    dict(keyword=4.0, mixed=3),  # mypy: ignore[arg-type]
                ),
            ),
        ),
        (
            fully_mixed_function,
            (("one", "two", "3"), dict(keyword=4.0)),
            FunctionArgumentsTypeCheckingError,
        ),
        (
            fully_mixed_function,
            (("one", "two"), dict(keyword=None, mixed=())),
            FunctionArgumentsTypeCheckingError(
                InvalidArguments(
                    [
                        InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                            Parameter("mixed", Parameter.POSITIONAL_OR_KEYWORD, annotation=int), ()
                        ),
                        InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                            Parameter("keyword", Parameter.KEYWORD_ONLY, annotation=float), None
                        ),
                    ]
                ),
                FunctionArguments(
                    ("one", "two"),  # mypy: ignore[arg-type]
                    dict(keyword=None, mixed=()),  # mypy: ignore[arg-type]
                ),
            ),
        ),
        (
            fully_mixed_function,
            (("pos_one", "pos_two", 3, False, True, 7), dict(kwarg=(), keyword=6.0, kwarg2=((),))),
            FunctionArgumentsTypeCheckingError(
                InvalidArguments(
                    [
                        InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                            Parameter("args", Parameter.VAR_POSITIONAL, annotation=bool),
                            (False, True, 7),
                        )
                    ]
                ),
                FunctionArguments(
                    ("pos_one", "pos_two", 3, False, True, 7),  # mypy: ignore[arg-type]
                    dict(kwarg=(), keyword=6.0, kwarg2=((),)),  # mypy: ignore[arg-type]
                ),
            ),
        ),
        (
            fully_mixed_function,
            (("one", "two"), dict(keyword=1.0, mixed=None, kwarg=(), kwargx=[])),
            FunctionArgumentsTypeCheckingError(
                InvalidArguments(
                    [
                        InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                            Parameter("mixed", Parameter.POSITIONAL_OR_KEYWORD, annotation=int),
                            None,
                        ),
                        InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                            Parameter("kwargs", Parameter.VAR_KEYWORD, annotation=tuple),
                            dict(kwarg=(), kwargx=[]),
                        ),
                    ]
                ),
                FunctionArguments(
                    ("one", "two"),  # mypy: ignore[arg-type]
                    dict(keyword=1.0, mixed=None, kwarg=(), kwargx=[]),  # mypy: ignore[arg-type]
                ),
            ),
        ),
        (partially_typed_arguments_function, ((1, True, "3", 4.0), {}), "abcd"),
        (partially_typed_arguments_function, ((1, object(), "3", object()), {}), "abcd"),
        (
            partially_typed_arguments_function,
            ((None, object(), 3.0, object()), {}),
            FunctionArgumentsTypeCheckingError(
                InvalidArguments(
                    [
                        InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                            Parameter("a", Parameter.POSITIONAL_OR_KEYWORD, annotation=int), None
                        ),
                        InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                            Parameter("c", Parameter.POSITIONAL_OR_KEYWORD, annotation=str), 3.0
                        ),
                    ]
                ),
                FunctionArguments(
                    (None, object(), 3.0, object())  # mypy: ignore[arg-type]
                ),
            ),
        ),
        (untyped_arguments_function, ((object(),), dict(y=object(), z=object())), 123),
        (untyped_arguments_function, ((), dict(x=object(), y=object(), z=object())), 123),
        (untyped_arguments_function, ((object(),) * 3, {}), FunctionBindingError),
        (untyped_return_function, ((3,), {}), 3),
        (invalid_return_type_function_with_args, ((True,), {}), True),
        (
            invalid_return_type_function_with_args,
            ((1,), {}),
            FunctionReturnTypeCheckingError(InvalidReturnValue._from_annotation(bool, 1)),
        ),
        (
            invalid_return_type_function_with_args,
            (("one",), {}),
            FunctionArgumentsTypeCheckingError(
                InvalidArguments(
                    [
                        InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                            Parameter("x", Parameter.POSITIONAL_OR_KEYWORD, annotation=int), "one"
                        )
                    ]
                ),
                FunctionArguments(
                    ("one",)  # mypy: ignore[arg-type]
                ),
            ),
        ),
        (
            wrong_return_type_function,
            ((), {}),
            FunctionReturnTypeCheckingError(InvalidReturnValue._from_annotation(str, 4)),
        ),
        # Lambdas
        (lambda x, y: x + y, ((1, 2), {}), 3),
        (lambda *xs: xs, ((1, 2), {}), (1, 2)),
        (lambda **ys: ys, ((), dict(a=1, b=2)), dict(a=1, b=2)),
        (lambda *xs: xs, ((), {}), ()),
        (lambda **ys: ys, ((), {}), {}),
        (lambda x, y: x + y, ((), {}), FunctionBindingError),
        (lambda *xs: xs, ((1, 2), dict(c=3)), FunctionBindingError),
        (lambda **ys: ys, ((0,), dict(a=1, b=2)), FunctionBindingError),
        (
            incorrect_default_argument_function,
            ((5,), {}),
            FunctionDefaultArgumentsTypeCheckingError(
                [
                    InvalidDefaultArgument._from_parameter(
                        Parameter(
                            "x", Parameter.POSITIONAL_OR_KEYWORD, default="str", annotation=int
                        )
                    )
                ]
            ),
        ),
        (
            incorrect_default_arguments_function,
            ((object(), 4), dict(z=False)),
            FunctionDefaultArgumentsTypeCheckingError(
                [
                    InvalidDefaultArgument._from_parameter(
                        Parameter("y", Parameter.POSITIONAL_OR_KEYWORD, default=3.5, annotation=int)
                    ),
                    InvalidDefaultArgument._from_parameter(
                        Parameter("z", Parameter.KEYWORD_ONLY, default=None, annotation=bool)
                    ),
                ]
            ),
        ),
        # Overloads
        (
            binary_overloaded_function,
            ((False, False), {}),
            OverloadTypeCheckingError._from_callable(
                binary_overloaded_function,
                OverloadReturnTypeCheckingError(
                    InvalidReturnValue._from_annotation(Literal[True], False), 2
                ),
            ),
        ),
        (binary_overloaded_function, ((False, True), {}), True),
        (binary_overloaded_function, ((True, False), {}), False),
        (
            binary_overloaded_function,
            ((True, True), {}),
            OverloadTypeCheckingError._from_callable(
                binary_overloaded_function,
                OverloadReturnTypeCheckingError(
                    InvalidReturnValue._from_annotation(Literal[False], True), 1
                ),
            ),
        ),
        (
            binary_overloaded_function,
            ((True, True, True), {}),
            FunctionTypeCheckingError._from_callable(
                binary_overloaded_function,
                FunctionBindingError(
                    FunctionArguments((True, True, True)),  # mypy: ignore[arg-type]
                    TypeError("too many positional arguments"),
                ),
            ),
        ),
        (
            binary_overloaded_function,
            ((3, -1), {}),
            FunctionTypeCheckingError(
                binary_overloaded_function,
                Signature.from_callable(binary_overloaded_function),
                FunctionArgumentsTypeCheckingError(
                    InvalidArguments(
                        [
                            InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                                inspect.Parameter(
                                    "x", Parameter.POSITIONAL_OR_KEYWORD, annotation=bool
                                ),
                                3,
                            ),
                            InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                                inspect.Parameter(
                                    "y", Parameter.POSITIONAL_OR_KEYWORD, annotation=bool
                                ),
                                -1,
                            ),
                        ]
                    ),
                    FunctionArguments(
                        (3, -1)  # mypy: ignore[arg-type]
                    ),
                ),
            ),
        ),
        (
            widening_overloaded_function,
            ((), {}),
            OverloadTypeCheckingError._from_callable(
                widening_overloaded_function,
                OverloadReturnTypeCheckingError(
                    InvalidReturnValue._from_annotation(Literal[0], 1), 1
                ),
            ),
        ),
        (widening_overloaded_function, ((3,), {}), 4),
        (
            widening_overloaded_function,
            ((3.5,), {}),
            OverloadTypeCheckingError._from_callable(
                widening_overloaded_function,
                OverloadReturnTypeCheckingError(InvalidReturnValue._from_annotation(int, 4.5), 2),
            ),
        ),
        (
            widening_overloaded_function,
            ((3.5j,), {}),
            FunctionTypeCheckingError._from_callable(
                widening_overloaded_function,
                FunctionReturnTypeCheckingError(
                    InvalidReturnValue._from_annotation(int | float, 1 + 3.5j)
                ),
            ),
        ),
        (
            widening_overloaded_function,
            ((), dict(x=3)),
            FunctionTypeCheckingError._from_callable(
                widening_overloaded_function,
                FunctionBindingError(
                    FunctionArguments(
                        (),
                        frozendict(x=3),  # mypy: ignore[arg-type]
                    ),
                    TypeError("got an unexpected keyword argument 'x'"),
                ),
            ),
        ),
        (
            widening_overloaded_function,
            ((1, 2, 3), {}),
            OverloadTypeCheckingError._from_callable(
                widening_overloaded_function,
                NoMatchingOverloadError(
                    FunctionArguments(
                        (1, 2, 3),  # mypy: ignore[arg-type]
                        frozendict(),
                    )
                ),
            ),
        ),
        (
            widening_overloaded_function,
            ((1, 2, 3, 4), {}),
            OverloadTypeCheckingError._from_callable(
                widening_overloaded_function,
                NoMatchingOverloadError(
                    FunctionArguments(
                        (1, 2, 3, 4),  # mypy: ignore[arg-type]
                        frozendict(),
                    )
                ),
            ),
        ),
        (
            overloaded_function_with_incorrect_default_argument,
            ((True,), {}),
            OverloadDefaultArgumentsTypeCheckingError(
                InvalidDefaultArguments(
                    [
                        InvalidDefaultArgument._from_parameter(  # mypy: ignore[list-item]
                            Parameter(
                                "y",
                                Parameter.POSITIONAL_OR_KEYWORD,
                                default=0.0,
                                annotation=Literal[False],
                            )
                        )
                    ]
                ),
                1,
            ),
        ),
        (
            overloaded_function_with_multiple_incorrect_default_arguments,
            ((), {}),
            OverloadDefaultArgumentsTypeCheckingError(
                InvalidDefaultArguments(
                    [
                        InvalidDefaultArgument._from_parameter(  # mypy: ignore[list-item]
                            Parameter(
                                "y", Parameter.POSITIONAL_OR_KEYWORD, default=7.5j, annotation=float
                            )
                        )
                    ]
                ),
                2,
            ),
        ),
        (one_overload_function, ((1.0,), {}), NoMatchingOverloadError),
        (partially_typed_overloaded_function, ((0,), {}), 0),
        (partially_typed_overloaded_function, ((1, False), {}), 1),
        (partially_typed_overloaded_function, ((1, True), {}), 1),
        (
            partially_typed_overloaded_function,
            ((1,), {}),
            OverloadReturnTypeCheckingError(InvalidReturnValue._from_annotation(Literal[0], 1), 1),
        ),
        (
            partially_typed_overloaded_function,
            ((0, False), {}),
            OverloadReturnTypeCheckingError(InvalidReturnValue._from_annotation(Literal[1], 0), 2),
        ),
        # Type variables
        (misused_string_or_bytes, (("x", "y"), {}), "xy"),
        (misused_string_or_bytes, (("x", b"y"), {}), "xb'y'"),
        (misused_string_or_bytes, ((b"x", "y"), {}), "b'x'y"),
        (misused_string_or_bytes, ((b"x", b"y"), {}), "b'x'b'y'"),
        (misused_string_or_bytes, ((None, b"y"), {}), FunctionArgumentsTypeCheckingError),
        (none_bound, ((None,), {}), None),
        (none_bound, ((10,), {}), 10),
        (no_constraints, ((15,), {}), NestedMalformedTypeError),
        (single_constraint, ((10,), {}), 10),
        (single_constraint, ((10.5,), {}), FunctionArgumentsTypeCheckingError),
        (tuple_bound, (((int, int, str),), {}), str),
        (tuple_bound, (((int, int, "no"),), {}), FunctionReturnTypeCheckingError),
        (ScopedTypeVariables.foo, ((None, 2), {}), 2),
        (ScopedTypeVariables.foo, ((None, "2"), {}), FunctionReturnTypeCheckingError),
        (ScopedTypeVariables.bar, ((None, lambda: None), {}), NestedUnknownTypeError),
        (self_bounded, ((None,), {}), NestedMalformedTypeError),
        (double_bounded, ((None,), {}), NestedMalformedTypeError),
    ],
)
def test_type_check_function(
    fn: Callable, inputs: tuple[tuple[Any, ...], dict[str, Any]], expected: Any
) -> None:
    args, kwargs = inputs
    validate_type_checked_function_call(lambda: type_check(fn)(*args, **kwargs), expected)


@pt.mark.parametrize(
    "fn, inputs, type_check_kwargs, expected",
    [
        # All combinations.
        (no_argument_function, ((), {}), dict(), None),
        (no_argument_function, ((), {}), dict(validate_arguments=True), None),
        (no_argument_function, ((), {}), dict(validate_arguments=False), None),
        (no_argument_function, ((), {}), dict(validate_return=True), None),
        (no_argument_function, ((), {}), dict(validate_return=False), None),
        (
            no_argument_function,
            ((), {}),
            dict(validate_arguments=False, validate_return=False),
            None,
        ),
        (
            no_argument_function,
            ((), {}),
            dict(validate_arguments=True, validate_return=False),
            None,
        ),
        (
            no_argument_function,
            ((), {}),
            dict(validate_arguments=False, validate_return=True),
            None,
        ),
        (no_argument_function, ((), {}), dict(validate_arguments=True, validate_return=True), None),
        # Different errors based on args.
        (
            positional_only_arg_fn,
            (("4",), {}),
            dict(validate_arguments=True),
            FunctionArgumentsTypeCheckingError,
        ),
        (positional_only_arg_fn, ((1, 2), {}), dict(validate_arguments=True), FunctionBindingError),
        (positional_only_arg_fn, ((1, 2), {}), dict(validate_arguments=False), TypeError),
        (
            positional_only_arg_fn,
            ((2.5,), {}),
            dict(validate_arguments=False),
            FunctionReturnTypeCheckingError,
        ),
        (
            positional_only_arg_fn,
            ((2.5,), {}),
            dict(validate_arguments=False, validate_return=False),
            3.5,
        ),
        (
            positional_only_arg_fn,
            (("4",), {}),
            dict(validate_arguments=False, validate_return=False),
            TypeError,
        ),
        # Argument default checking
        (
            incorrect_default_argument_function,
            ((), {}),
            dict(validate_arguments=False),
            FunctionReturnTypeCheckingError,
        ),
        (
            incorrect_default_argument_function,
            (("oops",), {}),
            dict(validate_arguments=False),
            FunctionReturnTypeCheckingError,
        ),
        (
            incorrect_default_argument_function,
            (("oops",), {}),
            dict(validate_arguments=False, validate_return=False),
            "oops",
        ),
        (
            incorrect_default_argument_function,
            (("oops",), {}),
            dict(validate_arguments=True, validate_return=False),
            FunctionDefaultArgumentsTypeCheckingError,
        ),
        (
            incorrect_default_arguments_function,
            ((object(), 4), dict(z=False)),
            dict(validate_arguments=False),
            7,
        ),
        # Unknown types
        (
            unknown_return_type_function,
            ((), {}),
            dict(validate_return=True),
            NestedUnknownTypeError,
        ),
        (unknown_return_type_function, ((), {}), dict(validate_return=False), ""),
        (
            unknown_argument_type_function,
            (("yes",), {}),
            dict(validate_arguments=True),
            NestedUnknownTypeError,
        ),
        (unknown_argument_type_function, (("yes",), {}), dict(validate_arguments=False), ""),
        # Overload errors
        (
            binary_overloaded_function,
            ((True, 3), {}),
            dict(validate_arguments=False),
            FunctionTypeCheckingError(
                binary_overloaded_function,
                Signature.from_callable(binary_overloaded_function),
                FunctionReturnTypeCheckingError(InvalidReturnValue._from_annotation(bool, 3)),
            ),
        ),
        (
            overloaded_function_with_multiple_incorrect_default_arguments,
            ((), {}),
            dict(validate_arguments=False),
            IndexError,
        ),
        (
            overloaded_function_with_multiple_incorrect_default_arguments,
            ((None,), {}),
            dict(validate_arguments=False),
            None,
        ),
        (
            overloaded_function_with_multiple_incorrect_default_arguments,
            ((3j,), {}),
            dict(validate_arguments=False),
            FunctionReturnTypeCheckingError(InvalidReturnValue._from_annotation(float | None, 3j)),
        ),
    ],
)
@pt.mark.filterwarnings("ignore::dynamic_type_checker.warnings.DisabledTypeCheckingWarning")
def test_type_check_function_partial(
    fn: Callable,
    inputs: tuple[tuple[Any, ...], dict[str, Any]],
    type_check_kwargs: dict[str, bool],
    expected: Any,
) -> None:
    args, kwargs = inputs
    validate_type_checked_function_call(
        lambda: type_check(**type_check_kwargs)(fn)(*args, **kwargs), expected
    )


@pt.mark.typed
def test_check_non_checked_function_warning() -> None:
    with pt.warns(DisabledTypeCheckingWarning) as record:
        checked_no_argument_function = type_check(
            no_argument_function, validate_arguments=False, validate_return=False
        )
    assert checked_no_argument_function is no_argument_function

    assert len(record) == 1
    w = record[0]
    assert str(w.message) == snapshot(
        "Both `validate_arguments` and `validate_return` are set to `False`. `no_argument_function` will not be type checked."
    )
    assert w.filename == __file__


@pt.mark.typed
def test_check_no_type_check_function_warning() -> None:
    try:
        with pt.warns(DisabledTypeCheckingWarning) as record:
            checked_no_argument_function = type_check(typing.no_type_check(no_argument_function))
        assert checked_no_argument_function is no_argument_function

        assert len(record) == 1
        w = record[0]
        assert str(w.message) == snapshot(
            "Trying to type check a function decorated with `@no_type_check`. `no_argument_function` will not be type checked."
        )
        assert w.filename == __file__
    finally:
        del no_argument_function.__no_type_check__  # mypy: ignore[attr-defined]  # ty: ignore[missing-attribute]


@pt.mark.typed
def test_no_type_check_checked_function_warning() -> None:
    unchecked_function = typing.no_type_check(type_check(positional_only_arg_fn))

    unchecked_function(1.5j)  # mypy: ignore[arg-type]  # ty: ignore[invalid-argument-type]


@pt.mark.typed
def test_no_type_check_combined_with_classmethod(subtests: pt.Subtests) -> None:
    expected = snapshot(
        "Trying to type check a function decorated with `@no_type_check`. `test_no_type_check_combined_with_classmethod.<locals>.C1.c1` will not be type checked."
    )
    with subtests.test("type check on no type check on classmethod"):
        with pt.warns(DisabledTypeCheckingWarning) as record:

            class C1:
                @type_check
                @typing.no_type_check
                @classmethod
                def c1(cls) -> None: ...

        assert len(record) == 1
        w = record[0]
        assert str(w.message) == expected
        assert w.filename == __file__

    with subtests.test("type check on classmethod on no type check"):
        with pt.warns(DisabledTypeCheckingWarning) as record:

            class C2:
                @type_check
                @classmethod
                @typing.no_type_check
                def c2(cls) -> None: ...

        assert len(record) == 1
        w = record[0]
        assert str(w.message) == get_snapshot_value(expected).replace("1", "2")
        assert w.filename == __file__

    with subtests.test("no type check on type check on classmethod"):

        class C3:
            @typing.no_type_check
            @type_check
            @classmethod
            def c3(cls, x: int) -> None: ...

        C3.c3(None)  # ty: ignore[invalid-argument-type]

    with subtests.test("no type check on classmethod on type check "):

        class C4:
            @typing.no_type_check
            @classmethod
            @type_check
            def c4(cls, x: int) -> None: ...

        with pt.raises(FunctionTypeCheckingError):
            C4.c4(None)  # ty: ignore[invalid-argument-type]


class ClassWithManyVariants:
    def raw_static_method(a: int, *, r: Any = 0) -> int:  # mypy: ignore[misc]  # ruff: ignore[instance-method-receiver-not-named-self]
        return r

    static_method = staticmethod(type_check(raw_static_method))

    def raw_class_method(cls, a: int, *, r: Any = 0) -> int:  # ruff: ignore[instance-method-receiver-not-named-self]
        return r

    class_method = classmethod(
        type_check(raw_class_method)  # mypy: ignore[var-annotated, arg-type]
    )

    def raw_instance_method(self, a: int, /, r: Any = 0) -> int:
        return r

    instance_method = type_check(raw_instance_method)

    def raw_valid_property_method(self) -> int:
        return 0

    valid_property_method = property(type_check(raw_valid_property_method))

    def raw_invalid_property_method(self) -> str:
        return 0  # mypy: ignore[return-value]  # ty: ignore[invalid-explicit-return]

    invalid_property_method = property(type_check(raw_invalid_property_method))

    @overload
    def overloaded_instance_method(self) -> int: ...
    @overload
    def overloaded_instance_method(self, x: float, /) -> int: ...
    @type_check
    def overloaded_instance_method(self, x: float = 0.0) -> int | float:
        if x.is_integer():
            return int(x)
        return x

    @classmethod
    @overload
    def overloaded_class_method(cls) -> int: ...
    @overload
    @classmethod
    def overloaded_class_method(cls, x: int, /) -> int: ...
    @classmethod
    @type_check
    def overloaded_class_method(cls, *args: int) -> int:
        return sum(args, start=0)


class_with_many_variants = ClassWithManyVariants()


class ClassWithDifferentDescriptors:
    @type_check
    @staticmethod
    def accurate_staticmethod(x: int) -> int:
        return x

    @type_check
    @staticmethod
    def inaccurate_staticmethod(x: str) -> int:
        return x  # mypy: ignore[return-value]  # ty: ignore[invalid-explicit-return]

    @type_check
    @classmethod
    def accurate_classmethod(cls, x: int) -> int:
        return x

    @type_check
    @classmethod
    def inaccurate_classmethod(cls, x: str) -> int:
        return x  # mypy: ignore[return-value]  # ty: ignore[invalid-explicit-return]

    @overload
    @classmethod
    def overloaded_classmethod(cls, x: int) -> int: ...

    @classmethod
    @overload
    def overloaded_classmethod(cls, x: str) -> str: ...

    @type_check
    @classmethod
    def overloaded_classmethod(cls, x: Any) -> Any:
        if isinstance(x, int):
            return x + 0.5
        return x

    @overload
    @staticmethod
    def overloaded_staticmethod(x: int) -> int: ...

    @staticmethod
    @overload
    def overloaded_staticmethod(x: str) -> str: ...

    @type_check
    @staticmethod
    def overloaded_staticmethod(x: Any) -> Any:
        if isinstance(x, int):
            return x - 0.5
        return x

    @type_check  # ty: ignore[invalid-argument-type]
    @classmethod
    @functools.cache
    def cached_function(cls, x: str) -> int:
        if not x:
            return None  # mypy: ignore[return-value]  # ty: ignore[invalid-explicit-return]
        return 0

    @overload
    def cached_overloaded_function(self, x: int) -> int: ...

    @overload
    def cached_overloaded_function(self, x: str) -> str: ...

    @type_check
    @functools.cache  # ruff: ignore[cached-instance-method]
    def cached_overloaded_function(self, x: Any) -> Any:
        return str(x)


class_with_different_descriptors = ClassWithDifferentDescriptors()


@pt.mark.parametrize(
    "fn, inputs, expected",
    [
        (ClassWithManyVariants.static_method, ((3,), {}), 0),
        (ClassWithManyVariants.instance_method, ((None, 1), {}), 0),
        (class_with_many_variants.instance_method, ((1, 2), {}), 2),
        (lambda: class_with_many_variants.valid_property_method, ((), {}), 0),
        (
            ClassWithManyVariants.static_method,
            (("3",), {}),
            FunctionTypeCheckingError._from_callable(
                ClassWithManyVariants.raw_static_method,
                FunctionArgumentsTypeCheckingError(
                    InvalidArguments(
                        [
                            InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                                Parameter("a", Parameter.POSITIONAL_OR_KEYWORD, annotation=int), "3"
                            )
                        ]
                    ),
                    FunctionArguments(
                        ("3",)  # mypy: ignore[arg-type]
                    ),
                ),
            ),
        ),
        (
            ClassWithManyVariants.class_method,
            ((0,), dict(r=None)),
            FunctionTypeCheckingError._from_callable(
                ClassWithManyVariants.raw_class_method,
                FunctionReturnTypeCheckingError(InvalidReturnValue._from_annotation(int, None)),
            ),
        ),
        (ClassWithManyVariants.instance_method, ((None, 1, 2), dict(r=None)), FunctionBindingError),
        (
            ClassWithManyVariants.instance_method,
            ((None, 7.5), {}),
            FunctionArgumentsTypeCheckingError(
                InvalidArguments(
                    [
                        InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                            Parameter("a", Parameter.POSITIONAL_ONLY, annotation=int), 7.5
                        )
                    ]
                ),
                FunctionArguments(
                    (None, 7.5)  # mypy: ignore[arg-type]
                ),
            ),
        ),
        (
            class_with_many_variants.instance_method,
            ((7.5,), {}),
            FunctionTypeCheckingError._from_callable(
                class_with_many_variants.instance_method,
                FunctionArgumentsTypeCheckingError(
                    InvalidArguments(
                        [
                            InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                                Parameter("a", Parameter.POSITIONAL_ONLY, annotation=int), 7.5
                            )
                        ]
                    ),
                    FunctionArguments(
                        (7.5,)  # mypy: ignore[arg-type]
                    ),
                ),
            ),
        ),
        (
            class_with_many_variants.instance_method,
            ((7,), dict(r="false")),
            FunctionReturnTypeCheckingError(InvalidReturnValue._from_annotation(int, "false")),
        ),
        (
            lambda: class_with_many_variants.invalid_property_method,
            ((), {}),
            FunctionReturnTypeCheckingError(InvalidReturnValue._from_annotation(str, 0)),
        ),
        (ClassWithManyVariants().overloaded_instance_method, ((), {}), 0),
        (
            ClassWithManyVariants().overloaded_instance_method,
            ((2.5,), {}),
            OverloadReturnTypeCheckingError,
        ),
        (ClassWithManyVariants().overloaded_class_method, ((1, 2), {}), NoMatchingOverloadError),
        # Different descriptors
        (ClassWithDifferentDescriptors.accurate_staticmethod, ((3,), {}), 3),
        (
            ClassWithDifferentDescriptors.accurate_staticmethod,
            (("x",), {}),
            FunctionArgumentsTypeCheckingError,
        ),
        (
            ClassWithDifferentDescriptors.inaccurate_staticmethod,
            (("x",), {}),
            FunctionReturnTypeCheckingError,
        ),
        (ClassWithDifferentDescriptors.accurate_classmethod, ((3,), {}), 3),
        (
            ClassWithDifferentDescriptors.accurate_classmethod,
            (("x",), {}),
            FunctionArgumentsTypeCheckingError,
        ),
        (
            ClassWithDifferentDescriptors.inaccurate_classmethod,
            (("x",), {}),
            FunctionReturnTypeCheckingError,
        ),
        (ClassWithDifferentDescriptors.overloaded_staticmethod, (("x",), {}), "x"),
        (
            ClassWithDifferentDescriptors.overloaded_staticmethod,
            ((2.0,), {}),
            NoMatchingOverloadError,
        ),
        (
            ClassWithDifferentDescriptors.overloaded_staticmethod,
            ((2,), {}),
            OverloadReturnTypeCheckingError,
        ),
        (ClassWithDifferentDescriptors.cached_function, (("x",), {}), 0),
        (ClassWithDifferentDescriptors.cached_function, (("y",), {}), 0),
        (
            ClassWithDifferentDescriptors.cached_function,
            ((None,), {}),
            FunctionArgumentsTypeCheckingError,
        ),
        (
            ClassWithDifferentDescriptors.cached_function,
            (("",), {}),
            FunctionReturnTypeCheckingError,
        ),
        (class_with_different_descriptors.cached_overloaded_function, (("",), {}), ""),
        (
            class_with_different_descriptors.cached_overloaded_function,
            ((None,), {}),
            NoMatchingOverloadError,
        ),
        (
            class_with_different_descriptors.cached_overloaded_function,
            ((5,), {}),
            OverloadReturnTypeCheckingError,
        ),
    ],
)
def test_type_check_function_already_wrapped(
    fn: Callable, inputs: tuple[tuple[Any, ...], dict[str, Any]], expected: Any
) -> None:
    args, kwargs = inputs
    validate_type_checked_function_call(lambda: fn(*args, **kwargs), expected)


@pt.mark.typed
def test_cache_type_check_function() -> None:

    def uncached_function(x: Any, y: int) -> int:
        return x

    cached_function = functools.cache(type_check(uncached_function))

    a = 1 << 123
    b = int(float(a))
    assert a is not b
    assert cached_function(a, 4) is cached_function(b, 4)

    with pt.raises(FunctionTypeCheckingError) as e1:
        cached_function(3, 4.5)
    assert e1.value.function is uncached_function
    assert type(e1.value.error) is FunctionArgumentsTypeCheckingError

    with pt.raises(FunctionTypeCheckingError) as e2:
        cached_function(3.5, 4)
    assert e2.value.function is uncached_function
    assert type(e2.value.error) is FunctionReturnTypeCheckingError


@pt.mark.typed
@typing.no_type_check
def test_type_check_overload(subtests: pt.Subtests) -> None:

    with subtests.test("overload function checked"):

        @overload
        @type_check
        def foo(x: int) -> int: ...

        @overload
        @type_check
        def foo(x: str) -> str: ...

        @type_check
        def foo(x: int | str) -> Any:
            return x

        foo(3)
        foo("3.5")

    with subtests.test("overload checked"):

        @overload
        def bar() -> None: ...

        with pt.raises(ValueError) as e:

            @type_check
            @overload
            def bar(x: int) -> None: ...

        def bar(x: int = 0) -> Any:
            return x

        bar(3.5)

        assert str(e.value) == snapshot(
            "Trying to type check an overload. Add `type_check` on the definition with the implementation and all overloads will be checked."
        )

    with subtests.test("overload and definition checked"):

        @overload
        def baz() -> None: ...

        with pt.raises(ValueError) as e:

            @type_check
            @overload
            def baz(x: int) -> None: ...

        @type_check
        def bar(x: int = 0) -> Any:
            return x

        with pt.raises(OverloadTypeCheckingError) as e:
            bar(3)

        assert type(e.value.error) == OverloadReturnTypeCheckingError


def generate_error(function: types.FunctionType, /) -> DynamicTypeCheckingError:
    try:
        type_check(function)
    except DynamicTypeCheckingError as e:
        return e
    raise AssertionError("unreachable")


def catch_strict[**P](
    func: Callable[P, Any], /, *args: P.args, **kwargs: P.kwargs
) -> DynamicTypeCheckingError:
    try:
        func(*args, **kwargs)
    except DynamicTypeCheckingError as e:
        return e
    return unreachable()


@pt.mark.parametrize(
    "error, error_msg",
    [
        (
            FunctionTypeCheckingError._from_callable(
                positional_only_arg_fn,
                FunctionArgumentsTypeCheckingError(
                    InvalidArguments(
                        [
                            InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                                Parameter("x", Parameter.POSITIONAL_ONLY, annotation=int), ()
                            )
                        ]
                    ),
                    FunctionArguments(
                        ((),)  # mypy: ignore[arg-type]
                    ),
                ),
            ),
            snapshot(
                "Error while type checking arguments in call `positional_only_arg_fn(())`↩ - Parameter `x: int` received `()`↩ Signature is `positional_only_arg_fn(x: int, /) -> int`"
            ),
        ),
        (
            FunctionTypeCheckingError._from_callable(
                fully_mixed_function,
                FunctionArgumentsTypeCheckingError(
                    InvalidArguments(
                        [
                            InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                                Parameter("mixed", Parameter.POSITIONAL_OR_KEYWORD, annotation=int),
                                (),
                            ),
                            InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                                Parameter("keyword", Parameter.KEYWORD_ONLY, annotation=float), None
                            ),
                        ]
                    ),
                    FunctionArguments(
                        (1, False, True),  # mypy: ignore[arg-type]
                        dict(mixed=(), keyword=None),  # mypy: ignore[arg-type]
                    ),
                ),
            ),
            snapshot(
                "Error while type checking arguments in call `fully_mixed_function(1, False, True, mixed=(), keyword=None)`↩ - Parameter `mixed: int` received `()`↩ - Parameter `keyword: float` received `None`↩ Signature is `fully_mixed_function(pos_one: str, pos_two: str, /, mixed: int, *args: bool, keyword: float, **kwargs: tuple) -> tuple`"
            ),
        ),
        (
            FunctionTypeCheckingError._from_callable(
                untyped_arguments_function,
                FunctionArgumentsTypeCheckingError(
                    InvalidArguments(
                        [
                            InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                                Parameter("z", Parameter.KEYWORD_ONLY, annotation=Parameter.empty),
                                None,
                            )
                        ]
                    ),
                    FunctionArguments(
                        (1, 2),  # mypy: ignore[arg-type]
                        dict(z=None),  # mypy: ignore[arg-type]
                    ),
                ),
            ),
            snapshot(
                "Error while type checking arguments in call `untyped_arguments_function(1, 2, z=None)`↩ - Parameter `z` received `None`↩ Signature is `untyped_arguments_function(x, *, y, z) -> int`"
            ),
        ),
        (
            FunctionTypeCheckingError._from_callable(
                variadic_arg_function,
                FunctionArgumentsTypeCheckingError(
                    InvalidArguments(
                        [
                            InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                                Parameter("a", Parameter.VAR_POSITIONAL, annotation=bool),
                                ("a", True, "c"),
                            )
                        ]
                    ),
                    FunctionArguments(
                        ("a", True, "c")  # mypy: ignore[arg-type]
                    ),
                ),
            ),
            snapshot(
                "Error while type checking arguments in call `variadic_arg_function('a', True, 'c')`↩ - Parameter `*a: bool` received `('a', True, 'c')`↩ Signature is `variadic_arg_function(*args: bool) -> tuple`"
            ),
        ),
        (
            FunctionTypeCheckingError._from_callable(
                fully_mixed_function,
                FunctionArgumentsTypeCheckingError(
                    InvalidArguments(
                        [
                            InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                                Parameter("kw", Parameter.VAR_KEYWORD, annotation=tuple),
                                dict(a=(), b="true", c=None),
                            )
                        ]
                    ),
                    FunctionArguments(
                        ("a", "b"),  # mypy: ignore[arg-type]
                        dict(a=(), b="true", c=None),  # mypy: ignore[arg-type]
                    ),
                ),
            ),
            snapshot(
                "Error while type checking arguments in call `fully_mixed_function('a', 'b', a=(), b='true', c=None)`↩ - Parameter `**kw: tuple` received `(a=(), b='true', c=None)`↩ Signature is `fully_mixed_function(pos_one: str, pos_two: str, /, mixed: int, *args: bool, keyword: float, **kwargs: tuple) -> tuple`"
            ),
        ),
        (
            FunctionTypeCheckingError._from_callable(
                fully_mixed_function,
                FunctionArgumentsTypeCheckingError(
                    InvalidArguments(
                        [
                            InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                                Parameter("pos_one", Parameter.POSITIONAL_ONLY, annotation=str), 1
                            ),
                            InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                                Parameter("mixed", Parameter.POSITIONAL_OR_KEYWORD, annotation=int),
                                None,
                            ),
                            InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                                Parameter("args", Parameter.VAR_POSITIONAL, annotation=bool),
                                (False, True, 7),
                            ),
                            InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                                Parameter("kwargs", Parameter.VAR_KEYWORD, annotation=tuple),
                                dict(kwarg=(), kwargx=[]),
                            ),
                        ]
                    ),
                    FunctionArguments(
                        (1, False, True, 7),  # mypy: ignore[arg-type]
                        dict(mixed=None, kwarg=(), kwargx=[]),  # mypy: ignore[arg-type]
                    ),
                ),
            ),
            snapshot(
                "Error while type checking arguments in call `fully_mixed_function(1, False, True, 7, mixed=None, kwarg=(), kwargx=[])`↩ - Parameter `pos_one: str` received `1`↩ - Parameter `mixed: int` received `None`↩ - Parameter `*args: bool` received `(False, True, 7)`↩ - Parameter `**kwargs: tuple` received `(kwarg=(), kwargx=[])`↩ Signature is `fully_mixed_function(pos_one: str, pos_two: str, /, mixed: int, *args: bool, keyword: float, **kwargs: tuple) -> tuple`"
            ),
        ),
        (
            FunctionTypeCheckingError._from_callable(
                variadic_kwarg_function,
                FunctionArgumentsTypeCheckingError(
                    InvalidArguments(
                        [
                            InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                                Parameter("kwargs", Parameter.VAR_KEYWORD, annotation=str),
                                {"not a valid keyword": 3, "is": 4, "<-": 5},
                            )
                        ]
                    ),
                    FunctionArguments(
                        (),
                        {"not a valid keyword": 3, "is": 4, "<-": 5},  # mypy: ignore[arg-type]
                    ),
                ),
            ),
            snapshot(
                "Error while type checking arguments in call `variadic_kwarg_function(not a valid keyword=3, is=4, <-=5)`↩ - Parameter `**kwargs: str` received `(not a valid keyword=3, is=4, <-=5)`↩ Signature is `variadic_kwarg_function(**kwargs: str) -> dict`"
            ),
        ),
        (
            FunctionTypeCheckingError._from_callable(
                keyword_arg_fn,
                FunctionReturnTypeCheckingError(
                    InvalidReturnValue._from_annotation(float, "string")
                ),
            ),
            snapshot(
                "Error while type checking return value from 'keyword_arg_fn'↩ - Return expected `float`, received `'string'`↩ Signature is `keyword_arg_fn(*, seq: tuple, idx: int) -> float`"
            ),
        ),
        (
            FunctionTypeCheckingError._from_callable(
                invalid_return_type_function_with_args,
                FunctionReturnTypeCheckingError(InvalidReturnValue._from_annotation(float, 2)),
            ),
            snapshot(
                "Error while type checking return value from 'invalid_return_type_function_with_args'↩ - Return expected `float`, received `2`↩ Signature is `invalid_return_type_function_with_args(x: int) -> bool`"
            ),
        ),
        (
            FunctionTypeCheckingError._from_callable(
                incorrect_default_argument_function,
                FunctionDefaultArgumentsTypeCheckingError(
                    [
                        InvalidDefaultArgument._from_parameter(
                            Parameter(
                                "x", Parameter.POSITIONAL_OR_KEYWORD, default="str", annotation=int
                            )
                        )
                    ]
                ),
            ),
            snapshot(
                "Error while type checking default arguments of 'incorrect_default_argument_function'↩ - Parameter `x: int` has default `'str'`↩ Signature is `incorrect_default_argument_function(x: int = 'str') -> int`"
            ),
        ),
        (
            FunctionTypeCheckingError._from_callable(
                incorrect_default_arguments_function,
                FunctionDefaultArgumentsTypeCheckingError(
                    [
                        InvalidDefaultArgument._from_parameter(
                            Parameter(
                                "y", Parameter.POSITIONAL_OR_KEYWORD, default=3.5, annotation=int
                            )
                        ),
                        InvalidDefaultArgument._from_parameter(
                            Parameter("z", Parameter.KEYWORD_ONLY, default=None, annotation=bool)
                        ),
                    ]
                ),
            ),
            snapshot(
                "Error while type checking default arguments of 'incorrect_default_arguments_function'↩ - Parameter `y: int` has default `3.5`↩ - Parameter `z: bool` has default `None`↩ Signature is `incorrect_default_arguments_function(x='str', /, y: int = 3.5, *, z: bool = None) -> int`"
            ),
        ),
        (
            FunctionTypeCheckingError._from_callable(
                lambda x, y=3: None,
                FunctionBindingError(
                    FunctionArguments(
                        (),
                        frozendict(x=1, y=2, z=3),  # mypy: ignore[arg-type]
                    ),
                    TypeError("<lambda>() got an unexpected keyword argument 'z'"),
                ),
            ),
            snapshot(
                "Error binding arguments in call `<lambda>(x=1, y=2, z=3)`↩ \"<lambda>() got an unexpected keyword argument 'z'\"↩ Signature is `<lambda>(x, y=3)`"
            ),
        ),
        (
            FunctionTypeCheckingError._from_callable(
                lambda *xs: xs,
                FunctionBindingError(
                    FunctionArguments(
                        (),
                        frozendict(z=3),  # mypy: ignore[arg-type]
                    ),
                    TypeError("<lambda>() got an unexpected keyword argument 'z'"),
                ),
            ),
            snapshot(
                "Error binding arguments in call `<lambda>(z=3)`↩ \"<lambda>() got an unexpected keyword argument 'z'\"↩ Signature is `<lambda>(*xs)`"
            ),
        ),
        (
            FunctionTypeCheckingError._from_callable(
                invalid_return_type_function_with_args,
                FunctionBindingError(
                    FunctionArguments(),
                    TypeError(
                        "invalid_return_type_function_with_args() takes 0 positional arguments but 2 were given"
                    ),
                ),
            ),
            snapshot(
                'Error binding arguments in call `invalid_return_type_function_with_args()`↩ "invalid_return_type_function_with_args() takes 0 positional arguments but 2 were given"↩ Signature is `invalid_return_type_function_with_args(x: int) -> bool`'
            ),
        ),
        (
            FunctionTypeCheckingError._from_callable(
                variadic_arg_function,
                FunctionBindingError(
                    FunctionArguments(("a", "b", "c")),  # mypy: ignore[arg-type]
                    TypeError(
                        "variadic_arg_function() takes 0 positional arguments but 3 were given"
                    ),
                ),
            ),
            snapshot(
                "Error binding arguments in call `variadic_arg_function('a', 'b', 'c')`↩ \"variadic_arg_function() takes 0 positional arguments but 3 were given\"↩ Signature is `variadic_arg_function(*args: bool) -> tuple`"
            ),
        ),
        (
            FunctionTypeCheckingError._from_callable(
                ClassWithManyVariants.raw_invalid_property_method,
                FunctionReturnTypeCheckingError(InvalidReturnValue._from_annotation(str, 0)),
            ),
            snapshot(
                "Error while type checking return value from 'ClassWithManyVariants.raw_invalid_property_method'↩ - Return expected `str`, received `0`↩ Signature is `ClassWithManyVariants.raw_invalid_property_method(self) -> str`"
            ),
        ),
        (
            FunctionTypeCheckingError._from_callable(
                binary_overloaded_function,
                FunctionReturnTypeCheckingError(InvalidReturnValue._from_annotation(str, 0)),
            ),
            snapshot(
                "Error while type checking return value from 'binary_overloaded_function'↩ - Return expected `str`, received `0`↩ Signature is `binary_overloaded_function(x: bool, y: bool) -> bool`"
            ),
        ),
        (
            FunctionTypeCheckingError._from_callable(
                binary_overloaded_function,
                FunctionArgumentsTypeCheckingError(
                    InvalidArguments(
                        [
                            InvalidArgument._from_parameter(  # mypy: ignore[list-item]
                                Parameter("y", Parameter.KEYWORD_ONLY, annotation=bool), 7
                            )
                        ]
                    ),
                    FunctionArguments(
                        (True, 7)  # mypy: ignore[arg-type]
                    ),
                ),
            ),
            snapshot(
                "Error while type checking arguments in call `binary_overloaded_function(True, 7)`↩ - Parameter `y: bool` received `7`↩ Signature is `binary_overloaded_function(x: bool, y: bool) -> bool`"
            ),
        ),
        (
            OverloadTypeCheckingError._from_callable(
                widening_overloaded_function,
                OverloadReturnTypeCheckingError(
                    InvalidReturnValue._from_annotation(Literal[0], 1), 1
                ),
            ),
            snapshot(
                "Error while type checking return value from 'widening_overloaded_function'↩ - Return expected `Literal[0]`, received `1`↩ Arguments matched overload 1↩ The overloads are↩ 1. `widening_overloaded_function() -> Literal[0]`↩ 2. `widening_overloaded_function(x: Any) -> int`↩ 3. `widening_overloaded_function(x: Any, y: Any) -> int`"
            ),
        ),
        (
            FunctionTypeCheckingError._from_callable(
                widening_overloaded_function,
                FunctionBindingError(
                    FunctionArguments(
                        (),
                        frozendict(x=3),  # mypy: ignore[arg-type]
                    ),
                    TypeError("got an unexpected keyword argument 'x'"),
                ),
            ),
            snapshot(
                "Error binding arguments in call `widening_overloaded_function(x=3)`↩ \"got an unexpected keyword argument 'x'\"↩ Signature is `widening_overloaded_function(*args: Any) -> int | float`"
            ),
        ),
        (
            OverloadTypeCheckingError._from_callable(
                widening_overloaded_function,
                NoMatchingOverloadError(
                    FunctionArguments(
                        (2.0,),  # mypy: ignore[arg-type]
                        frozendict(),
                    )
                ),
            ),
            snapshot(
                "No overload matched `widening_overloaded_function(2.0)`↩ The overloads are↩ 1. `widening_overloaded_function() -> Literal[0]`↩ 2. `widening_overloaded_function(x: Any) -> int`↩ 3. `widening_overloaded_function(x: Any, y: Any) -> int`"
            ),
        ),
        (
            OverloadTypeCheckingError._from_callable(
                widening_overloaded_function,
                NoMatchingOverloadError(
                    FunctionArguments(
                        (),
                        frozendict(x="1", y=None),  # mypy: ignore[arg-type]
                    )
                ),
            ),
            snapshot(
                "No overload matched `widening_overloaded_function(x='1', y=None)`↩ The overloads are↩ 1. `widening_overloaded_function() -> Literal[0]`↩ 2. `widening_overloaded_function(x: Any) -> int`↩ 3. `widening_overloaded_function(x: Any, y: Any) -> int`"
            ),
        ),
        (
            OverloadTypeCheckingError._from_callable(
                widening_overloaded_function,
                NoMatchingOverloadError(
                    FunctionArguments(
                        (1, "2"),  # mypy: ignore[arg-type]
                        frozendict(z="12"),  # mypy: ignore[arg-type]
                    )
                ),
            ),
            snapshot(
                "No overload matched `widening_overloaded_function(1, '2', z='12')`↩ The overloads are↩ 1. `widening_overloaded_function() -> Literal[0]`↩ 2. `widening_overloaded_function(x: Any) -> int`↩ 3. `widening_overloaded_function(x: Any, y: Any) -> int`"
            ),
        ),
        (
            OverloadTypeCheckingError._from_callable(
                overloaded_function_with_incorrect_default_argument,
                NoMatchingOverloadError(
                    FunctionArguments(
                        (1, "2")  # mypy: ignore[arg-type]
                    )
                ),
            ),
            snapshot(
                "No overload matched `overloaded_function_with_incorrect_default_argument(1, '2')`↩ The overloads are↩ 1. `overloaded_function_with_incorrect_default_argument(x: bool, y: Literal[False] = 0.0) -> float`↩ 2. `overloaded_function_with_incorrect_default_argument(x: bool, y: bool = False) -> Any`↩ 3. `overloaded_function_with_incorrect_default_argument(x: bool, y: Literal[False] = 0.0) -> float`"
            ),
        ),
        (
            FunctionTypeCheckingError._from_callable(
                overloaded_function_with_incorrect_default_argument,
                FunctionBindingError(
                    FunctionArguments(
                        (1, "2")  # mypy: ignore[arg-type]
                    ),
                    TypeError("invalid arguments"),
                ),
            ),
            snapshot(
                "Error binding arguments in call `overloaded_function_with_incorrect_default_argument(1, '2')`↩ \"invalid arguments\"↩ Signature is `overloaded_function_with_incorrect_default_argument(x: bool, y: bool = False) -> Any`"
            ),
        ),
        (
            OverloadTypeCheckingError._from_callable(
                overloaded_function_with_multiple_incorrect_default_arguments,
                OverloadDefaultArgumentsTypeCheckingError(
                    InvalidDefaultArguments(
                        [
                            InvalidDefaultArgument._from_parameter(  # mypy: ignore[list-item]
                                Parameter(
                                    "y",
                                    Parameter.POSITIONAL_OR_KEYWORD,
                                    default=7.5j,
                                    annotation=float,
                                )
                            )
                        ]
                    ),
                    2,
                ),
            ),
            snapshot(
                "Error while type checking default arguments of 'overloaded_function_with_multiple_incorrect_default_arguments'↩ - Parameter `y: float` has default `7.5j`↩ This happens in overload 2↩ The overloads are↩ 1. `overloaded_function_with_multiple_incorrect_default_arguments(x: int = 7) -> int`↩ 2. `overloaded_function_with_multiple_incorrect_default_arguments(y: float = 7.5j) -> float`↩ 3. `overloaded_function_with_multiple_incorrect_default_arguments(z: None = ()) -> None`"
            ),
        ),
        (
            OverloadTypeCheckingError._from_callable(
                overloaded_function_with_multiple_incorrect_default_arguments,
                OverloadDefaultArgumentsTypeCheckingError(
                    InvalidDefaultArguments(
                        [
                            InvalidDefaultArgument._from_parameter(  # mypy: ignore[list-item]
                                Parameter(
                                    "z",
                                    Parameter.POSITIONAL_OR_KEYWORD,
                                    default=7.5j,
                                    annotation=float,
                                )
                            )
                        ]
                    ),
                    3,
                ),
            ),
            snapshot(
                "Error while type checking default arguments of 'overloaded_function_with_multiple_incorrect_default_arguments'↩ - Parameter `z: float` has default `7.5j`↩ This happens in overload 3↩ The overloads are↩ 1. `overloaded_function_with_multiple_incorrect_default_arguments(x: int = 7) -> int`↩ 2. `overloaded_function_with_multiple_incorrect_default_arguments(y: float = 7.5j) -> float`↩ 3. `overloaded_function_with_multiple_incorrect_default_arguments(z: None = ()) -> None`"
            ),
        ),
        (
            OverloadTypeCheckingError._from_callable(
                one_overload_function,
                NoMatchingOverloadError(
                    FunctionArguments(
                        (2.0,)  # mypy: ignore[arg-type]
                    )
                ),
            ),
            snapshot(
                "No overload matched `one_overload_function(2.0)`↩ The overloads are↩ 1. `one_overload_function(x: int) -> int`"
            ),
        ),
        (
            generate_error(self_bounded),  # mypy: ignore[arg-type]
            snapshot("`T` is not a valid type. The type alias `T` is defined in terms of itself."),
        ),
        (
            generate_error(double_bounded),  # mypy: ignore[arg-type]
            snapshot(
                "`tuple[T, U]` is not a valid type. The types `T` and `U` are defined in terms of each other."
            ),
        ),
        (
            catch_strict(
                ClassWithDifferentDescriptors.accurate_classmethod,
                "oops",  # mypy: ignore[arg-type]  # ty: ignore[invalid-argument-type]
            ),
            snapshot(
                "Error while type checking arguments in call `ClassWithDifferentDescriptors.accurate_classmethod(<class 'dynamic_type_checker.type_check_test.ClassWithDifferentDescriptors'>, 'oops')`↩ - Parameter `x: int` received `'oops'`↩ Signature is `ClassWithDifferentDescriptors.accurate_classmethod(cls, x: int) -> int`"
            ),
        ),
        (
            catch_strict(ClassWithDifferentDescriptors.inaccurate_classmethod, "oops"),
            snapshot(
                "Error while type checking return value from 'ClassWithDifferentDescriptors.inaccurate_classmethod'↩ - Return expected `int`, received `'oops'`↩ Signature is `ClassWithDifferentDescriptors.inaccurate_classmethod(cls, x: str) -> int`"
            ),
        ),
        (
            catch_strict(
                ClassWithDifferentDescriptors.accurate_staticmethod,
                "oops",  # mypy: ignore[arg-type]  # ty: ignore[invalid-argument-type]
            ),
            snapshot(
                "Error while type checking arguments in call `ClassWithDifferentDescriptors.accurate_staticmethod('oops')`↩ - Parameter `x: int` received `'oops'`↩ Signature is `ClassWithDifferentDescriptors.accurate_staticmethod(x: int) -> int`"
            ),
        ),
        (
            catch_strict(ClassWithDifferentDescriptors.inaccurate_staticmethod, "oops"),
            snapshot(
                "Error while type checking return value from 'ClassWithDifferentDescriptors.inaccurate_staticmethod'↩ - Return expected `int`, received `'oops'`↩ Signature is `ClassWithDifferentDescriptors.inaccurate_staticmethod(x: str) -> int`"
            ),
        ),
        (
            catch_strict(
                ClassWithDifferentDescriptors.overloaded_staticmethod,  # mypy: ignore[arg-type]
                None,  # ty: ignore[invalid-argument-type]
            ),
            snapshot(
                "No overload matched `ClassWithDifferentDescriptors.overloaded_staticmethod(None)`↩ The overloads are↩ 1. `ClassWithDifferentDescriptors.overloaded_staticmethod(x: int) -> int`↩ 2. `ClassWithDifferentDescriptors.overloaded_staticmethod(x: str) -> str`"
            ),
        ),
        (
            catch_strict(ClassWithDifferentDescriptors.overloaded_classmethod, 2),
            snapshot(
                "Error while type checking return value from 'ClassWithDifferentDescriptors.overloaded_classmethod'↩ - Return expected `int`, received `2.5`↩ Arguments matched overload 1↩ The overloads are↩ 1. `ClassWithDifferentDescriptors.overloaded_classmethod(cls, x: int) -> int`↩ 2. `ClassWithDifferentDescriptors.overloaded_classmethod(cls, x: str) -> str`"
            ),
        ),
        (
            catch_strict(
                class_with_different_descriptors.cached_overloaded_function,  # mypy: ignore[arg-type]
                None,  # ty: ignore[invalid-argument-type]
            ),
            snapshot(
                "No overload matched `ClassWithDifferentDescriptors.cached_overloaded_function(<dynamic_type_checker.type_check_test.ClassWithDifferentDescriptors object at [ID]>, None)`↩ The overloads are↩ 1. `ClassWithDifferentDescriptors.cached_overloaded_function(self, x: int) -> int`↩ 2. `ClassWithDifferentDescriptors.cached_overloaded_function(self, x: str) -> str`"
            ),
        ),
    ],
)
def test_check_function_error_msg(error: DynamicTypeCheckingError, error_msg: str) -> None:
    assert format_error(error) == error_msg


@pt.mark.typed
def test_check_function_wrapping_properties(subtests: pt.Subtests) -> None:
    def foo(x: int) -> None: ...

    type_checked_foo = type_check(foo)

    with subtests.test("equality"):
        assert type_checked_foo == foo

    with subtests.test("display"):
        assert replace_id(str(type_checked_foo)) == replace_id(str(foo))

    with subtests.test("name"):
        assert type_checked_foo.__name__ == foo.__name__  # ty: ignore[missing-attribute]

    with subtests.test("doc"):
        assert inspect.getdoc(type_checked_foo) == inspect.getdoc(foo)

    with subtests.test("signature"):
        assert inspect.signature(type_checked_foo) == inspect.signature(foo)

    with subtests.test("source"):
        assert inspect.getsource(type_checked_foo) == inspect.getsource(foo)
