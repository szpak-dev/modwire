class ExampleFirst
  alias example_early example_source
  def example_source; end
  alias example_middle example_source
  def example_source; end
  alias example_chain example_middle
  alias example_late example_source
end
class ExampleSecond
  alias example_missing example_source
end
