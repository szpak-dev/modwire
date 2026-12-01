class ExampleOwner
  attr_reader :example_default
  private
  attr_reader :example_private, :example_repeated
  protected
  attr_accessor :example_protected
  public
  attr_writer :example_repeated

  def example_assign
    @example_private = 1
    @example_private = 2
  end
end
