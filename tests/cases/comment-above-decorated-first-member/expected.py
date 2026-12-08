class Engineer:
    name: str

    # the status, read from the table
    @property
    def status(self):
        return self._status
