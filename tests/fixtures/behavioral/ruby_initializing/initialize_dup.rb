class ExampleDefault
  public
  def initialize_dup; end
end
class ExampleOverride
  def initialize_dup; end
  public :initialize_dup
end
class ExampleSingleton
  def self.initialize_dup; end
end
class ExampleSingletonScope
  class << self
    def initialize_dup; end
  end
end
