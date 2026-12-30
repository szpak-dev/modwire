class Enum
end
class ExampleValues < Enum
  EXAMPLE_STRING = 'example'
  def initialize
    @example_changed = nil
  end
end
