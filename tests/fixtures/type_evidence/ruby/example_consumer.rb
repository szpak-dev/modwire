class ExampleBase
end

class ExampleConsumer < ExampleBase
  def example_types(&example_block)
    example_block
  end
end
