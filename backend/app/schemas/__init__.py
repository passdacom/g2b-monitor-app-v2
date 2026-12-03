from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class Input(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")


def fields(row):
    return {to_camel(col.key): getattr(row, col.key) for col in row.__table__.columns}
