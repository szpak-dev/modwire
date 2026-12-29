class ExampleBase
end

class ExampleConsumer < ExampleBase
  def example_types(&example_block)
    example_block
  end

  def example_void
    nil
  end

  def example_empty
  end
end
