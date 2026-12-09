class ExampleProperties
  attr_reader :example_read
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
