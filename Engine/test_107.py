"""Regression tests for the grid/optimizer boundary."""
import unittest
from unittest.mock import MagicMock,patch
from types import SimpleNamespace
import layout,smart


class Isolation(unittest.TestCase):
    def test_locked_profiles(self):
        for grid,lock in ((True,False),(False,True),(True,True)):
            host=MagicMock(auto_grid=grid,lock_size=lock,testing=False)
            service=object.__new__(smart.Smart)
            service.host=host
            service.preview=(15,1)
            service.goal=service.reserve=service.pages=MagicMock()
            service.scope=MagicMock()
            service.queue=MagicMock()
            service.display=MagicMock()
            with patch.object(smart.prefs,"save") as save:
                for choice in range(4):
                    service.scope.currentIndex.return_value=choice
                    for _,*values in smart.PRESETS:
                        service.values=lambda:values
                        service.apply()
                self.assertFalse(any(c.args[0]=="hb_grid_cap" for c in save.call_args_list))
            host.arrange.assert_not_called()
            host.resize_clients.assert_not_called()
            host.future_timer.start.assert_not_called()
            self.assertEqual(service.queue.call_count,20)

    def test_reconnect(self):
        slots=layout.Placement()
        keys=[(i,i,i) for i in range(1,13)]
        with patch.object(layout,"visible_rect",side_effect=lambda h:(h,0,h+1,1)):
            self.assertEqual(slots.ordered(keys[::-1]),keys)
            lost=keys.pop(4)
            self.assertEqual(slots.ordered(keys),keys)
            new=(15,15,15)
            self.assertEqual(slots.ordered(keys+[new])[4],new)
            slots.identities={15:"a",1:"b"}
            slots.slots={"a":0,"b":4}
            self.assertEqual(slots.ordered(keys+[new])[0],new)


if __name__=="__main__":
    unittest.main()
