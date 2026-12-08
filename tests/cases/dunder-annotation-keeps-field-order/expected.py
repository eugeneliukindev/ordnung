import attr


@attr.s(auto_attribs=True)
class NameCase:
    public: int
    _private: int
    __dunder__: int
    __tablename__ = "names"

    def name(self):
        return self.public
