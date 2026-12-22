"""AQR3 AUT Authority models.

The AQR3 key is (CountryCode, AuthorityInstanceId, AuthorityRole, Email). CountryCode
is instance-wide (settings.country_code_id), so `id`, `authority_role_id` and `email`
together identify a row. All three are editable, hence the separate key/values shape
on update — an UPDATE keyed on the new values would match nothing and leave the
original row in place.
"""
from typing import Optional

from pydantic import Field

from core.base_model import RavenBaseModel


class AuthorityKey(RavenBaseModel):
    """Identifies an existing authority."""
    id: str
    authority_role_id: str
    email: str

    def __getitem__(self, key):
        return super().__getattribute__(key)


class AuthorityModel(RavenBaseModel):

    # The three key columns, all NOT NULL in the schema. All three are editable, so
    # the online guide's widths apply here (AUT_02 50, AUT_04 150) and an older
    # longer value can be shortened in the same form.
    id: str = Field(..., max_length=50)
    authority_role_id: str
    email: str = Field(..., max_length=150)

    authority_name: str = Field(..., max_length=250)   # AUT_06

    # AQR3 AUT_09: "PersonName has to be filled in but reporting details on person's
    # name are necessary only for reporters who need access to the ReportNet3 ...
    # In other cases the attribute should be filled in as 'Not Reported'". The form
    # starts it at 'Not Reported'; the AUT export writes that for an older empty row.
    person_name: str = Field('Not Reported', min_length=1, max_length=150)

    # Nullable in the schema, and Manager.vue turns a blank field into null before
    # posting, so these have to accept it — declaring them required `str` rejected a
    # row the database would have taken.
    authority_url: Optional[str] = Field(None, max_length=250)   # AUT_07
    # AUT_08 is varchar(500) in the online guide (the column since migration 046).
    authority_address: Optional[str] = Field(None, max_length=500)
    authority_instance_id: Optional[str] = None
    authority_status_id: Optional[str] = None

    def __getitem__(self, key):
        return super().__getattribute__(key)
