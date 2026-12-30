"""Input rules shared by the request schemas."""

from typing import Annotated

from pydantic import StringConstraints

# PostgreSQL text cannot hold NUL, so it is refused here instead of failing in the query.
RequiredText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, pattern=r"^[^\x00]+$")
]

# name@domain.tld in ASCII, with the characters a browser's email field accepts. Python and
# PostgreSQL lower-case only ASCII the same way, and the staff table requires lower case.
Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        max_length=254,
        pattern=r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$",
    ),
]
