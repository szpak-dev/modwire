def example_first():
    return 1

def example_second(example_value):
    return example_value

def example_caller():
    return example_second(example_first())
