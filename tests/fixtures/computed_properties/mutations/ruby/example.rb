class ExampleProperties
  def example_read
    1
  end
  attr_writer :example_write
  attr_accessor :example_value
end
class ExampleOrdinary
  def get_example
    1
  end
end
class ExampleEmpty
end
