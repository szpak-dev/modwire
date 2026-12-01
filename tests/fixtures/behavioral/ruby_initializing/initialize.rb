class ExampleDefault
  public
  def initialize; end
end
class ExampleOverride
  def initialize; end
  public :initialize
end
class ExampleSingleton
  def self.initialize; end
end
class ExampleSingletonScope
  class << self
    def initialize; end
  end
end
