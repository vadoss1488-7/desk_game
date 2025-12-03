from random import randint, choice

class Deffault_plate:
    def __init__(self, cost:int=0, _1_level:int=0, _2_level:int=0, _3_level:int=0):
        self.cost = cost
        self.rent = [_1_level, _2_level, _3_level]
        self.pawn = self.cost/2
        self.sell = (self.cost/4)*3
    
class Ultimate_plate:
    def __init__(self, name:str='', cash:int=0, chance:bool=False, rest:int=0):
        self.name = name
        self.cash = cash
        self.chance = chance
        self.rest = rest
    
    def chance_funk(self):
        pass

class User:
    def __init__(self, name:str, user_cash:int, color:str='', branches:list=[]):
        self.name = name
        self.user_cash = user_cash
        self.color = color
        self.branches = branches


class All_funks(Deffault_plate, Ultimate_plate, User):
    def dice(self) -> int:
        return randint(2, 12)
    
    def stock_exchange(self) -> int:
        return [randint(1, 6), randint(1, 6), randint(1, 6)]
    
    def tax(self, branches:list=[], diff:bool=True) -> int: 
        if diff:
            return len(branches)*200
        else:
            return len(branches)*500

    def income(self, index:int) -> int:
        if index == 1:
            return 1500
        elif index == 2:
            return 2000
        elif index == 3:
            return round(randint(5000, 15000)/50)*50
        elif index == 4:
            return 500
    

class Interace:
    def __init__(self):
        pass

class Main:
    def __init__(self):
        self.colors = ['red', 'purple', 'black', 'white']

    def start_game(self, col_of_user:int):
        users = list()
        for i in range(col_of_user):
            color = choice(self.colors)
            self.color.remove(color)
            users.append(User(f'user{i+1}', 15000, color))
        
        return users



if __name__ == '__main__':
    pass