class PipeSegment:
    def __init__(self, length=1.0, diameter=0.1, roughness=0.0001, uid=None):
        self.length = length
        self.diameter = diameter
        self.roughness = roughness
        self.uid = uid

    def to_dict(self):
        return {
            "length": self.length,
            "diameter": self.diameter,
            "roughness": self.roughness,
            "uid": self.uid,
        }

    def update_from_dict(self, data):
        self.length = float(data.get("length", self.length))
        self.diameter = float(data.get("diameter", self.diameter))
        self.roughness = float(data.get("roughness", self.roughness))
        self.uid = data.get("uid", self.uid)